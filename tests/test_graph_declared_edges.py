"""Declared model metadata is a graph input.

TaskDoc declares current_node, pills and atoms as references, and also its
references, depends_on and inherits_from. `from_drawer` is provenance, not a
declared reference. BoardDoc declares tasks, pills and rituals. Those
declarations only reach the snapshot as prose unless the declared fields are
read from the model, which is what these tests pin down.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from deskops.cli.main import main
from deskops.graph.checks import find_missing_graph_references
from deskops.graph.desk_graph import desk_graph_config
from deskops.graph.desk_graph import extract_declared_edges


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


TASK = """---
id: task-do-the-thing
status: active
current_node: ritual-execution
pills:
- desk/contexts/pill-guardrail.md
atoms:
- atom-do-the-thing
references:
- task-something-else
depends_on: []
inherits_from: []
from_drawer: desk/drawer/tasks/task-do-the-thing.md
---

# Do the thing
"""


def _build_desk(root: Path) -> None:
    write(root / "desk/tasks/task-do-the-thing.md", TASK)
    write(
        root / "desk/rituals/execution.md",
        "---\nid: ritual-execution\n---\n\n# Execution\n",
    )
    write(
        root / "desk/contexts/pill-guardrail.md",
        "---\nid: pill-guardrail\n---\n\n# Pill\n",
    )
    write(
        root / "desk/atoms/atom-do-the-thing.md",
        "---\nid: atom-do-the-thing\nfive_wh_one_plus: what\n---\n\n# Atom\n",
    )
    write(
        root / "desk/tasks/task-something-else.md",
        "---\nid: task-something-else\n---\n\n# Other\n",
    )
    write(
        root / "desk/tasks/Board.md",
        "---\nid: board-001\ntasks:\n- desk/tasks/task-do-the-thing.md\n---\n\n# Board\n",
    )


def test_declared_references_become_edges_with_the_field_as_role(tmp_path: Path) -> None:
    _build_desk(tmp_path)

    extraction = extract_declared_edges(tmp_path)
    task_edges = {
        (edge.role, edge.target_id) for edge in extraction.edges if edge.source_id == "task:task-do-the-thing"
    }

    assert ("current_node", "ritual:ritual-execution") in task_edges, "a task's lifecycle node is a ritual"
    assert ("pills", "pill:pill-guardrail") in task_edges
    assert ("atoms", "atom:atom-do-the-thing") in task_edges
    assert ("references", "task:task-something-else") in task_edges


def test_board_task_reference_resolves_to_the_task_node(tmp_path: Path) -> None:
    _build_desk(tmp_path)

    extraction = extract_declared_edges(tmp_path)

    assert any(
        edge.source_id == "board:board-001" and edge.role == "tasks" and edge.target_id == "task:task-do-the-thing"
        for edge in extraction.edges
    )


def test_a_declared_field_holding_prose_is_not_an_unresolved_reference(tmp_path: Path) -> None:
    """Ritual steps are instruction text; edge targets are workflow node names."""
    write(
        tmp_path / "desk/rituals/ritual-phase.md",
        "---\n"
        "id: ritual-phase\n"
        "steps:\n"
        "- Identify the ready dependency layer of tasks whose prerequisites are satisfied.\n"
        "- '1. Store the reformulation at `runs/subagents/<run-dir>/preflight.md`.'\n"
        "- '1. Run a gate: give one fresh subagent only the TaskDoc.'\n"
        "---\n\n# Phase\n",
    )
    write(
        tmp_path / "desk/primitives/edges/edge-task-x-close-to-complete.md",
        "---\nid: edge-task-x-close-to-complete\nsource: task-x\ntarget: complete\n---\n\n# Edge\n",
    )

    extraction = extract_declared_edges(tmp_path)

    assert extraction.missing_targets == []
    assert all("prerequisites" not in edge.target_id for edge in extraction.edges)
    assert not any(edge.source_id == "ritual:ritual-phase" and edge.role == "steps" for edge in extraction.edges), (
        "Ritual steps are prose, not StepDoc containment"
    )


def test_from_drawer_is_provenance_not_a_declared_reference(tmp_path: Path) -> None:
    _build_desk(tmp_path)
    write(tmp_path / "desk/drawer/tasks/task-do-the-thing.md", "---\nid: task-do-the-thing\n---\n\n# Drawer\n")

    present = extract_declared_edges(tmp_path)
    assert not any(
        edge.source_id == "task:task-do-the-thing" and edge.role == "from_drawer" for edge in present.edges
    ), "from_drawer is provenance and contributes no declared edge"

    (tmp_path / "desk/drawer/tasks/task-do-the-thing.md").unlink()

    deleted = extract_declared_edges(tmp_path)
    assert [m for m in deleted.missing_targets if "drawer" in m.target_id] == []


LIVE_ISSUE = """# Live issue

## Kind

bug

This issue names `deskops/missing.py`.
"""


def test_live_issue_with_a_dangling_path_still_fails(tmp_path: Path, capsys) -> None:
    write(tmp_path / "desk/drawer/issues/issue-live.md", LIVE_ISSUE)

    findings = find_missing_graph_references(tmp_path)

    assert [(finding.target_id, finding.record) for finding in findings] == [("source_file:deskops/missing.py", None)]
    result = main(["graph", "missing", "--root", str(tmp_path)])

    captured = capsys.readouterr()
    assert result == 1
    assert "Missing graph references:" in captured.out
    assert "1 missing, 0 informational (0 planned_target)" in captured.out


def test_record_issue_with_the_same_dangling_path_is_informational(tmp_path: Path, capsys) -> None:
    write(
        tmp_path / "desk/drawer/issues/issue-archived.md",
        "---\nrecord: true\n---\n\n" + LIVE_ISSUE,
    )

    findings = find_missing_graph_references(tmp_path)

    assert [(finding.target_id, finding.record) for finding in findings] == [("source_file:deskops/missing.py", True)]
    result = main(["graph", "missing", "--root", str(tmp_path)])

    captured = capsys.readouterr()
    assert result == 0
    assert "Informational (archived records):" in captured.out
    assert "0 missing, 1 informational (0 planned_target)" in captured.out


@pytest.mark.parametrize(
    "status, record",
    [("closed", True), ("Closed: fixed", True), ("'closed'", True), ("open", None), ("closed-ish", None)],
)
def test_a_closed_issue_is_history_by_its_surfaces_closed_predicate(
    tmp_path: Path, status: str, record: bool | None
) -> None:
    """sldb's ``closed:`` on the issue surface reads the frontmatter status as ``deskops issue`` does."""
    write(tmp_path / "desk/drawer/issues/issue-old.md", f'---\nstatus: "{status}"\n---\n\n' + LIVE_ISSUE)

    findings = find_missing_graph_references(tmp_path)

    assert [(finding.target_id, finding.record) for finding in findings] == [("source_file:deskops/missing.py", record)]


def test_the_declared_desk_graph_names_the_reference_fields_the_models_declare() -> None:
    """The model-derived keys of ``project_graph`` in the desk declaration are what deskops' models declare."""
    from deskops import models

    def fields(model: type) -> tuple[str, ...]:
        return (*getattr(model, "__containment__", {}).keys(), *getattr(model, "__references__", []))

    def kind(model: type) -> str | None:
        types = (getattr(model, "__semantics__", None) or {}).get("type") or []
        return types[-1] if types else None

    classes = {name: value for name, value in vars(models).items() if isinstance(value, type)}
    config = desk_graph_config()
    assert config.fields_by_model == {name: fields(model) for name, model in classes.items()}
    assert config.kind_by_model == {
        name: "materialization" if k == "materialization_contract" else k
        for name, model in classes.items()
        if (k := kind(model))
    }
    for surface_kind in {surface.kind for surface in config.surfaces}:
        first = next(
            (
                getattr(models, name)
                for name in models.__all__
                if kind(getattr(models, name)) == surface_kind.removeprefix("drawer_")
            ),
            None,
        )
        assert config.fields_by_kind.get(surface_kind) == (fields(first) if first is not None else None)
