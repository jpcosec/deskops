"""Tasks with a lifecycle state from desks migrated before CC31 (task.debug of legacy states).

A terminal or drawer status with an empty history at ``ritual-execution`` is a state no
transition produces, so TaskDoc's validator (CC37) rejects it and sldb's store check stops at
the first such document. The seven fixtures are the five tasks of the shared_llm-gateway
reproduction (two superseded, one deferred, two draft after ``task_hands_to_closeout``) plus a
cancelled and a closed one (b6):

* ``deskops desk update`` (dry-run) lists what the table migrates and the tasks it does not
  decide, and writes nothing; ``--apply`` migrates (one ``<file>: <field> <before> -> <after>``
  line per field, b4), reports the rest with exit 1, and a second run migrates nothing (d1);
* ``deskops doctor`` reports each invalid task and goes on with every other check (d2, b9).

A non-terminal status with an empty history (``active``, ``ready_for_closeout``; task.debug of
non-terminal tasks, decision of the overlord) is migrated to ``draft`` at the entry node with a
migration note in its summary (n1-n5).
"""

from __future__ import annotations

import contextlib
import difflib
import io
import itertools
import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sldb.cli import main as sldb_main
from sldb.runtime.validation import extract_model_data

from deskops.core.models import TaskDoc
from deskops.core.models.task_lifecycle import (
    UNMIGRATABLE_SUGGESTION,
    legacy_state_migration,
    lifecycle_errors,
    lifecycle_table,
    migration_note,
    summary_with_migration_note,
)
from deskops.operations import DeskopsOperations
from deskops.surfaces.cli.commands.doctor import DoctorCLI
from deskops.surfaces.cli.main import main

ROOT = Path(__file__).resolve().parents[2]

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "golden" / "output"

#: (title, status, current_node, history): the b6 fixtures. The task id is the title's slug.
LEGACY = [
    ("Ci propio del gateway", "superseded", "ritual-execution", []),
    ("Workflow check obligatorio del gateway", "superseded", "ritual-execution", []),
    ("Tope por tipo y pedidos bloqueados", "deferred", "ritual-execution", []),
    ("Linea base de lint del gateway", "draft", "ritual-closeout", ["task_hands_to_testing", "task_hands_to_closeout"]),
    (
        "Logs de llm gateway servir sin pii",
        "draft",
        "ritual-closeout",
        ["task_hands_to_testing", "task_hands_to_closeout"],
    ),
    ("Cancelada heredada", "cancelled", "ritual-execution", []),
    ("Cerrada heredada", "closed", "ritual-execution", []),
]
MIGRATION_LINES = [
    "desk/tasks/task-cancelada-heredada.md: current_node ritual-execution -> ''",
    "desk/tasks/task-cerrada-heredada.md: current_node ritual-execution -> ''",
    "desk/tasks/task-ci-propio-del-gateway.md: history [] -> [superseded]",
    "desk/tasks/task-tope-por-tipo-y-pedidos-bloqueados.md: current_node ritual-execution -> ''",
    "desk/tasks/task-workflow-check-obligatorio-del-gateway.md: history [] -> [superseded]",
]
UNMIGRATABLE = [
    "desk/tasks/task-linea-base-de-lint-del-gateway.md",
    "desk/tasks/task-logs-de-llm-gateway-servir-sin-pii.md",
]
DRAFT_ERROR = "status: 'draft' does not follow history 'task_hands_to_closeout'; expected 'ready_for_closeout'"


def _legacy_text(text: str, status: str, node: str, history: list[str]) -> str:
    """The task as a pre-CC31 desk left it: the three fields written by hand, nothing else."""
    history_text = "history: []" if not history else "history:\n" + "\n".join(f"- {h}" for h in history)
    assert text.count("status: draft\n") == 1 and text.count("current_node: ritual-execution\n") == 1
    assert text.count("history: []\n") == 1
    return (
        text.replace("status: draft\n", f"status: {status}\n")
        .replace("current_node: ritual-execution\n", f"current_node: {node}\n")
        .replace("history: []\n", history_text + "\n")
    )


def _make_tasks(root: Path, rows: list[tuple[str, str, str, list[str]]]) -> dict[str, Path]:
    """Create each task tracked (as ``deskops add task`` does), then give it its legacy state."""
    paths: dict[str, Path] = {}
    operations = DeskopsOperations(root)
    for title, status, node, history in rows:
        payload = {
            "title": title,
            "goal": "g",
            "scope": "s",
            "implementation_path": "i",
            "done_when": "d",
            "validation": ["pytest"],
            "task_type": "task.code",
        }
        task_id = operations.create_task_bundle(payload).task_id
        path = root / "desk" / "tasks" / f"{task_id}.md"
        path.write_text(_legacy_text(path.read_text(encoding="utf-8"), status, node, history), encoding="utf-8")
        paths[path.relative_to(root).as_posix()] = path
    return paths


@pytest.fixture
def legacy_desk(lifecycle_desk: Path) -> tuple[Path, dict[str, Path]]:
    return lifecycle_desk, _make_tasks(lifecycle_desk, LEGACY)


@pytest.fixture
def migratable_desk(lifecycle_desk: Path) -> tuple[Path, dict[str, Path]]:
    rows = [row for row in LEGACY if row[1] != "draft"]
    return lifecycle_desk, _make_tasks(lifecycle_desk, rows)


def _sldb_check(root: Path) -> int:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        try:
            return int(sldb_main(["stores", "check", "--store", str(root / ".sldb"), "--pythonpath", str(ROOT)]) or 0)
        except SystemExit as exc:
            return exc.code if isinstance(exc.code, int) else 1


def _store_doc_invalid_paths(root: Path) -> set[str]:
    """The desk documents `sldb stores check` names with the store/doc-invalid finding."""
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "sldb",
            "stores",
            "check",
            "--store",
            str(root / ".sldb"),
            "--format",
            "json",
            "--pythonpath",
            str(ROOT),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    payload = json.loads(result.stdout or "{}")
    return {
        str(doc["path"])
        for model in payload.get("models") or []
        for doc in model.get("documents") or []
        if doc.get("note") == "doc_invalid"
    }


def _texts(paths: dict[str, Path]) -> dict[str, str]:
    return {rel: path.read_text(encoding="utf-8") for rel, path in paths.items()}


def _golden(name: str) -> str:
    return (GOLDEN_DIR / name).read_text(encoding="utf-8")


# ------------------------------------------------------------------ the table (d1, b7)
@pytest.mark.parametrize(
    ("status", "node", "expected"),
    [
        ("superseded", "ritual-execution", {"history": ([], ["superseded"])}),
        ("superseded", "", {"history": ([], ["superseded"])}),  # b7: an empty node gets it too
        ("superseded", "ritual-testing", {"history": ([], ["superseded"])}),
        *[
            (s, "ritual-execution", {"current_node": ("ritual-execution", "")})
            for s in ("closed", "resolved", "done", "complete", "cancelled")
        ],
        *[(s, "ritual-execution", {"current_node": ("ritual-execution", "")}) for s in ("deferred", "candidate")],
    ],
)
def test_the_table_migrates_each_legacy_status(status: str, node: str, expected: dict) -> None:
    assert lifecycle_errors(status, node, [])
    changes = legacy_state_migration(status, node, [])
    assert changes == expected
    after_node = changes.get("current_node", (node, node))[1]
    after_history = changes.get("history", ([], []))[1]
    assert lifecycle_errors(status, after_node, after_history) == []


@pytest.mark.parametrize("status", ["cancelled", "closed", "deferred", "candidate", "draft"])
def test_a_coherent_task_outside_the_lifecycle_is_not_touched(status: str) -> None:
    """b7: an empty node with a status of OUTSIDE_LIFECYCLE_STATUSES (cancelled added) is coherent."""
    assert legacy_state_migration(status, "", []) == {}
    payload = {"title": "T", "id": "task-t", "goal": "g", "scope": "s", "implementation_path": "i", "done_when": "d"}
    assert TaskDoc(**payload, status=status, current_node="", history=[]).status == status


@pytest.mark.parametrize(
    ("status", "node", "history"),
    [
        (
            "ready_for_closeout",
            "ritual-execution",
            ["task_hands_to_testing"],
        ),  # n4: a non-empty history stays with its owner
        ("draft", "ritual-closeout", ["task_hands_to_testing", "task_hands_to_closeout"]),
        ("draft", "ritual-testing", []),
        ("closed", "ritual-testing", ["task_hands_to_testing"]),
    ],
)
def test_any_other_incoherent_state_is_left_to_its_owner(status: str, node: str, history: list[str]) -> None:
    assert lifecycle_errors(status, node, history)
    assert legacy_state_migration(status, node, history) is None


# ------------------------------------------------------------------ non-terminal statuses (n1, n2)
@pytest.mark.parametrize(
    ("status", "node", "expected"),
    [
        ("active", "ritual-execution", {"status": ("active", "draft")}),
        ("ready_for_closeout", "ritual-execution", {"status": ("ready_for_closeout", "draft")}),
        (
            "active",
            "ritual-testing",
            {"status": ("active", "draft"), "current_node": ("ritual-testing", "ritual-execution")},
        ),
        (
            "blocked",
            "ritual-closeout",
            {"status": ("blocked", "draft"), "current_node": ("ritual-closeout", "ritual-execution")},
        ),
        ("in_progress", "", {"status": ("in_progress", "draft")}),  # an empty node stays empty
    ],
)
def test_the_table_migrates_a_non_terminal_status_with_an_empty_history_to_draft(
    status: str, node: str, expected: dict
) -> None:
    assert lifecycle_table().entry_node == "ritual-execution"
    assert lifecycle_errors(status, node, [])
    changes = legacy_state_migration(status, node, [])
    assert changes == expected
    after_node = changes.get("current_node", (node, node))[1]
    assert lifecycle_errors("draft", after_node, []) == []


def test_the_migration_note_is_one_line_before_the_previous_summary() -> None:
    day = datetime(2026, 11, 11, tzinfo=UTC).date()
    note = "Migrada a draft por deskops desk update: estado heredado 'active' sin history (2026-11-11)."
    assert migration_note("active", day) == note
    assert summary_with_migration_note("", "active", day) == note
    assert summary_with_migration_note("Antes.\nOtra línea.", "active", day) == f"{note} Antes. Otra línea."


#: (title, status, current_node, history): the reproduction's two tasks plus one at another node.
NON_TERMINAL = [
    ("Activa heredada", "active", "ritual-execution", []),
    ("Lista para testing heredada", "ready_for_closeout", "ritual-execution", []),
    ("Activa en testing heredada", "active", "ritual-testing", []),
]


def test_desk_update_apply_migrates_non_terminal_tasks_to_draft_with_a_note(lifecycle_desk: Path, capsys) -> None:
    root = lifecycle_desk
    paths = _make_tasks(root, NON_TERMINAL)
    # One task carries a summary, which the note keeps after it.
    testing = root / "desk" / "tasks" / "task-activa-en-testing-heredada.md"
    text = testing.read_text(encoding="utf-8")
    assert text.count("summary: ''\n") == 1
    testing.write_text(text.replace("summary: ''\n", "summary: 'Resumen previo: con dos puntos.'\n"), encoding="utf-8")
    before = _texts(paths)
    assert _sldb_check(root) != 0
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(root)]) == 1  # dry-run lists, writes nothing
    dry = capsys.readouterr().out
    assert "- Legacy task states to migrate: 3 task(s)" in dry
    assert "Invalid task documents" not in dry
    assert _texts(paths) == before

    today = datetime.now(UTC).date()
    assert main(["desk", "update", "--root", str(root), "--apply"]) == 0
    out = capsys.readouterr().out
    lines = out.splitlines(keepends=True)
    block = lines[0] + "".join(itertools.takewhile(lambda line: line.startswith("- desk/tasks/"), lines[1:]))
    assert block == _golden("desk_update_nonterminal_migration.text")
    assert "Invalid task documents" not in out
    assert "Skipped the other repairs" not in out

    after = _texts(paths)
    for (_title, status, _node, _history), (rel, path) in zip(NON_TERMINAL, paths.items(), strict=False):
        data = extract_model_data(TaskDoc, after[rel])  # the model reads it now
        assert data["status"] == "draft"
        assert data["current_node"] == "ritual-execution"
        assert data["history"] == []
        note = migration_note(status, today)
        expected = f"{note} Resumen previo: con dos puntos." if path == testing else note
        assert data["summary"] == expected
        # Only status, summary and (when it moved) current_node changed.
        diff = [
            d[2:].split(":", 1)[0]
            for d in difflib.ndiff(before[rel].splitlines(), after[rel].splitlines())
            if d[:1] in "+-"
        ]
        assert set(diff) == ({"status", "summary", "current_node"} if path == testing else {"status", "summary"}), diff
    assert _sldb_check(root) == 0

    assert main(["desk", "update", "--root", str(root), "--apply"]) == 0
    second = capsys.readouterr().out
    assert "Migrating legacy task states" not in second
    assert _texts(paths) == after


def test_doctor_points_a_non_terminal_task_to_desk_update(lifecycle_desk: Path, capsys) -> None:
    root = lifecycle_desk
    _make_tasks(root, NON_TERMINAL[:1])
    capsys.readouterr()
    assert main(["doctor", "--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert (
        "- Invalid task document: desk/tasks/task-activa-heredada.md: status: 'active' is not an entry status; "
        "a task with an empty history at 'ritual-execution' has status 'draft' (status changes only through "
        "deskops advance and deskops closeout). Migrate it with deskops desk update --apply.\n"
    ) in out
    assert UNMIGRATABLE_SUGGESTION not in out


# ------------------------------------------------------------------ desk update (d1, d2)
def test_desk_update_dry_run_lists_the_migration_and_the_undecided_tasks_and_writes_nothing(
    legacy_desk, capsys
) -> None:
    root, paths = legacy_desk
    before = _texts(paths)
    assert _sldb_check(root) != 0  # sldb stops at the first invalid task: the reproduction
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "- Legacy task states to migrate: 5 task(s)" in out
    for line in MIGRATION_LINES:
        assert f"  - {line}\n" in out
    assert "- Invalid task documents (not written): 2 task(s)" in out
    for rel in UNMIGRATABLE:
        assert f"  - {rel}: {DRAFT_ERROR}. To fix it, {UNMIGRATABLE_SUGGESTION}.\n" in out
    assert "- Invalid documents (not written)" not in out  # the frontmatter listing already names them
    assert "Migrating legacy task states" not in out
    assert _texts(paths) == before


def test_desk_update_apply_migrates_by_the_table_reports_the_rest_and_a_second_run_changes_nothing(
    legacy_desk, capsys
) -> None:
    root, paths = legacy_desk
    before = _texts(paths)
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(root), "--apply"]) == 1
    out = capsys.readouterr().out
    assert out.startswith("Migrating legacy task states...\n" + "".join(f"- {line}\n" for line in MIGRATION_LINES))
    assert "- Invalid task documents (not written): 2 task(s)" in out
    assert "Skipped the other repairs" not in out
    after = _texts(paths)
    for rel in UNMIGRATABLE:
        assert after[rel] == before[rel]
    for line in MIGRATION_LINES:
        rel = line.split(":", 1)[0]
        assert after[rel] != before[rel]
        extract_model_data(TaskDoc, after[rel])  # the model reads it now
        # Only the table's field moved.
        diff = [d for d in difflib.ndiff(before[rel].splitlines(), after[rel].splitlines()) if d[:1] in "+-"]
        assert diff in (
            ["- current_node: ritual-execution", "+ current_node: ''"],
            ["- history: []", "+ history:", "+ - superseded"],
        ), diff

    assert main(["desk", "update", "--root", str(root), "--apply"]) == 1
    second = capsys.readouterr().out
    assert "Migrating legacy task states" not in second
    assert "Legacy task states to migrate" not in second
    assert not any(line in second for line in MIGRATION_LINES)
    for rel in UNMIGRATABLE:
        assert f"  - {rel}: {DRAFT_ERROR}. To fix it, {UNMIGRATABLE_SUGGESTION}.\n" in second
    assert _texts(paths) == after


def test_desk_update_apply_on_a_fully_migratable_desk_leaves_a_store_that_checks(migratable_desk, capsys) -> None:
    root, paths = migratable_desk
    assert _sldb_check(root) != 0
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(root), "--apply"]) == 0
    out = capsys.readouterr().out
    lines = out.splitlines(keepends=True)
    block = lines[0] + "".join(itertools.takewhile(lambda line: line.startswith("- desk/tasks/"), lines[1:]))
    assert block == _golden("desk_update_legacy_migration.text")
    assert "Invalid task documents" not in out
    assert _sldb_check(root) == 0

    assert main(["desk", "update", "--root", str(root), "--apply"]) == 0
    assert "Migrating legacy task states" not in capsys.readouterr().out


def test_desk_update_apply_migrates_a_legacy_drawer_task_in_place(lifecycle_desk: Path, capsys) -> None:
    """A drawer task left deferred at a node (the 33 of the 26-11 reconciliation) is migrated
    where it lies: ``desk update --apply`` walks ``desk/drawer/tasks`` too, leaves it deferred
    with an empty node, and removes its legacy frontmatter keys there as well."""
    root = lifecycle_desk
    created = _make_tasks(root, [("Aparcada en el drawer heredada", "deferred", "ritual-execution", [])])
    source = next(iter(created.values()))
    drawer_path = root / "desk" / "drawer" / "tasks" / source.name
    drawer_path.parent.mkdir(parents=True, exist_ok=True)
    drawer_path.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    source.unlink()
    _with_frontmatter_lines(drawer_path, _legacy_keys_block(drawer_path.stem))
    drawer_rel = drawer_path.relative_to(root).as_posix()
    before = drawer_path.read_text(encoding="utf-8")
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(root)]) == 1  # dry-run lists, writes nothing
    out = capsys.readouterr().out
    assert "- Legacy task states to migrate: 1 task(s)" in out
    assert f"  - {drawer_rel}: current_node ritual-execution -> ''\n" in out
    assert f"{drawer_rel}: legacy frontmatter key checklists" in out
    assert drawer_path.read_text(encoding="utf-8") == before

    assert main(["desk", "update", "--root", str(root), "--apply"]) == 0
    out = capsys.readouterr().out
    assert f"- {drawer_rel}: current_node ritual-execution -> ''" in out
    assert f'- {drawer_rel}: removed routine = "routine-{drawer_path.stem}"' in out
    assert drawer_path.exists() and not source.exists()  # repaired in place, not moved
    after = drawer_path.read_text(encoding="utf-8")
    data = extract_model_data(TaskDoc, after)  # the model reads it now
    assert data["status"] == "deferred"
    assert data["current_node"] == ""
    assert "checklists" not in after and "routine" not in after

    assert main(["desk", "update", "--root", str(root), "--apply"]) == 0
    second = capsys.readouterr().out
    assert "Migrating legacy task states" not in second
    assert "Removing legacy task frontmatter keys" not in second
    assert drawer_path.read_text(encoding="utf-8") == after


def test_desk_update_apply_repairs_everything_with_an_invalid_document(
    lifecycle_desk: Path, capsys, sldb_cache
) -> None:
    """g2/g4b: with sldb naming the invalid task and going on, --apply keeps repairing the desk:
    the missing structure is scaffolded and the derived indexes are updated (no skipped repairs)."""
    root = lifecycle_desk
    paths = _make_tasks(root, [LEGACY[3]])
    rel = next(iter(paths))
    shutil.rmtree(root / "desk" / "drawer")
    sldb_cache(root)
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(root), "--apply"]) == 1  # the task waits for its owner
    out = capsys.readouterr().out
    assert "- Invalid task documents (not written): 1 task(s)" in out
    assert "- Missing desk structure: desk/drawer/" in out
    assert "Scaffolded missing desk structure." in out
    assert (root / "desk" / "drawer").is_dir()
    assert "Updated store derived indexes." in out
    assert "Skipped the other repairs" not in out
    assert _store_doc_invalid_paths(root) == {rel}


def test_desk_update_and_doctor_name_a_store_invalid_document_once(lifecycle_desk: Path, capsys, sldb_cache) -> None:
    """g3: the sldb store/doc-invalid finding lists a non-task invalid document, while the task
    listing stays the frontmatter one and is not repeated from the finding."""
    root = lifecycle_desk
    paths = _make_tasks(root, [LEGACY[3]])
    task_rel = next(iter(paths))
    ritual = root / "desk" / "rituals" / "phase.md"
    text = ritual.read_text(encoding="utf-8")
    assert text.count("id: ritual-phase\n") == 1
    ritual.write_text(text.replace("id: ritual-phase\n", ""), encoding="utf-8")
    sldb_cache(root)
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "- Invalid task documents (not written): 1 task(s)" in out
    assert "- Invalid documents (not written): 1 document(s)" in out
    assert "  - desk/rituals/phase.md: invalid: RitualDoc rejects desk/rituals/phase.md" in out
    assert f"  - {task_rel}: invalid: TaskCodeDoc rejects {task_rel}" not in out

    capsys.readouterr()
    assert main(["doctor", "--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert f"- Invalid task document: {task_rel}:" in out
    assert "- Invalid desk document: desk/rituals/phase.md: invalid: RitualDoc rejects desk/rituals/phase.md" in out
    assert f"- Invalid desk document: {task_rel}:" not in out
    # Scoped to the doc-invalid finding: sldb also alerts (store/model-shadowed, 0463a9b60)
    # on the local copies of the linked owner's models, a line of its own (- TaskCodeDoc: ...).
    assert not any("TaskCodeDoc rejects" in ln for ln in out.splitlines())


# ------------------------------------------------------------------ doctor (d2, b9)
def test_doctor_reports_each_invalid_task_and_runs_every_other_check(legacy_desk, capsys, monkeypatch) -> None:
    root, _paths = legacy_desk
    ran: list[str] = []
    original = DoctorCLI._check_models

    def _check_models(self, *args, **kwargs):
        ran.append("models")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(DoctorCLI, "_check_models", _check_models)
    capsys.readouterr()

    assert main(["doctor", "--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert out.startswith("Errors (the desk is broken):\n")
    findings = [line for line in out.splitlines() if line.startswith("- Invalid task document: ")]
    assert len(findings) == 7
    for line in MIGRATION_LINES:
        assert any(
            f.startswith(f"- Invalid task document: {line.split(':', 1)[0]}: ")
            and f.endswith("Migrate it with deskops desk update --apply.")
            for f in findings
        )
    unmigratable = [f for f in findings if UNMIGRATABLE_SUGGESTION in f]
    assert "\n".join(unmigratable) + "\n" == _golden("doctor_invalid_task.text")
    # sldb now reports the invalid tasks and goes on, and the frontmatter listing is not repeated
    # from its store/doc-invalid finding (g3).
    assert "SLDB store check crashed" not in out
    assert "- Invalid desk document: desk/tasks/" not in out
    # sldb's finding does not repeat the frontmatter listing (scoped: the model-shadowed
    # alert - TaskCodeDoc: a copy of ... is a different finding, sldb 0463a9b60).
    assert not any("TaskCodeDoc rejects" in ln for ln in out.splitlines())
    assert ran == ["models"]


# ------------------------------------------------------------------ closeout retire with a store (d3)
def _git(root: Path, *argv: str) -> str:
    return subprocess.run(["git", *argv], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


def test_retire_closes_two_invalid_tasks_one_after_the_other(lifecycle_desk: Path, capsys, sldb_cache) -> None:
    """sldb names each invalid task with store/doc-invalid and no longer stops the store on it:
    retire closes one while the other is still invalid, then the other, and the store checks."""
    root = lifecycle_desk
    rows = [
        ("Cerrada con historia heredada", "closed", "ritual-closeout", ["task_hands_to_testing"]),
        ("Cancelada con historia heredada", "cancelled", "ritual-closeout", ["task_hands_to_testing"]),
    ]
    paths = _make_tasks(root, rows)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "two invalid retirable tasks")
    head = _git(root, "rev-parse", "HEAD")
    first, second = sorted(Path(rel).stem for rel in paths)
    sldb_cache(root)

    def retire(task_id: str) -> int:
        return main(
            ["closeout", "retire", "--root", str(root), "--task", task_id, "--reason", "pre-CC31", "--ref", head]
        )

    capsys.readouterr()
    assert _store_doc_invalid_paths(root) == {f"desk/tasks/{first}.md", f"desk/tasks/{second}.md"}
    assert retire(first) == 0, capsys.readouterr().out
    assert "Closeout-Mode: legacy-resolved" in _git(root, "log", "-1", "--format=%B")
    assert not (root / "desk" / "tasks" / f"{first}.md").exists()
    assert _store_doc_invalid_paths(root) == {f"desk/tasks/{second}.md"}

    assert retire(second) == 0, capsys.readouterr().out
    assert not (root / "desk" / "tasks" / f"{second}.md").exists()
    assert _store_doc_invalid_paths(root) == set()
    assert _sldb_check(root) == 0


def test_retire_closes_a_task_migrated_to_superseded_with_only_superseded_in_its_history(
    migratable_desk, capsys, sldb_cache
) -> None:
    """After desk update --apply the legacy superseded task retires: its history is exactly
    [superseded], the closing commit is legacy-resolved and the store checks."""
    root, _paths = migratable_desk
    sldb_cache(root)
    capsys.readouterr()
    assert main(["desk", "update", "--root", str(root), "--apply"]) == 0, capsys.readouterr().out
    task = root / "desk" / "tasks" / "task-ci-propio-del-gateway.md"
    assert extract_model_data(TaskDoc, task.read_text(encoding="utf-8"))["history"] == ["superseded"]
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "migrated")
    head = _git(root, "rev-parse", "HEAD")
    capsys.readouterr()

    retire = ["closeout", "retire", "--root", str(root), "--task", task.stem, "--reason", "pre-CC31", "--ref", head]
    assert main(retire) == 0, capsys.readouterr().out
    assert "Closeout-Mode: legacy-resolved" in _git(root, "log", "-1", "--format=%B")
    assert not task.exists()
    assert _sldb_check(root) == 0


def test_desk_update_apply_exits_1_while_a_non_task_document_is_invalid(
    lifecycle_desk: Path, capsys, monkeypatch
) -> None:
    """The dry-run and --apply agree: a store/doc-invalid document that is not a task keeps both at 1."""
    root = lifecycle_desk
    monkeypatch.setattr(
        "deskops.surfaces.cli.commands.desk.invalid_document_findings",
        lambda _payload: [("desk/notes/x.md", "rejected by model")],
    )
    for argv in (["desk", "update", "--root", str(root)], ["desk", "update", "--root", str(root), "--apply"]):
        capsys.readouterr()
        assert main(argv) == 1
        assert "Invalid documents (not written): 1 document(s)" in capsys.readouterr().out


def test_desk_update_still_fails_when_the_store_check_fails(lifecycle_desk: Path, capsys, monkeypatch) -> None:
    """The kept branch: a store check that cannot run is an environment error."""

    def broken_check(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr("deskops.surfaces.cli.commands.desk.check_store", broken_check)
    # main turns the DeskopsEnvironmentError into its message and a failing exit code.
    capsys.readouterr()
    assert main(["desk", "update", "--root", str(lifecycle_desk)]) != 0
    assert "Could not check the store" in capsys.readouterr().err


# ------------------------------------------------------------------ closeout supersede of an undecided task
def test_supersede_closes_two_incoherent_tasks_one_after_the_other(lifecycle_desk: Path, capsys, sldb_cache) -> None:
    """The two gateway drafts after task_hands_to_closeout are both invalid under the same model:
    supersede reads each frontmatter, closes one while the other is still invalid, then the other."""
    root = lifecycle_desk
    rows = [row for row in LEGACY if row[1] == "draft"]
    paths = _make_tasks(root, rows)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "two incoherent drafts")
    head = _git(root, "rev-parse", "HEAD")
    first, second = sorted(Path(rel).stem for rel in paths)
    sldb_cache(root)

    def supersede(task_id: str) -> int:
        return main(
            ["closeout", "supersede", "--root", str(root), "--task", task_id, "--reason", "replaced", "--ref", head]
        )

    capsys.readouterr()
    assert _store_doc_invalid_paths(root) == {f"desk/tasks/{first}.md", f"desk/tasks/{second}.md"}
    assert supersede(first) == 0, capsys.readouterr().out
    message = _git(root, "log", "-1", "--format=%B")
    assert "Closeout-Mode: superseded" in message
    assert f"Task-Id: {first}" in message
    assert not (root / "desk" / "tasks" / f"{first}.md").exists()
    assert _store_doc_invalid_paths(root) == {f"desk/tasks/{second}.md"}

    assert supersede(second) == 0, capsys.readouterr().out
    assert not (root / "desk" / "tasks" / f"{second}.md").exists()
    assert _sldb_check(root) == 0


# ------------------------------------------------------------------ closeout resolved-by of an undecided task
def _resolved_by_desk(lifecycle_desk: Path, drafts: int) -> tuple[Path, list[str], str]:
    """``drafts`` gateway drafts after task_hands_to_closeout, plus a committed test: the work entered."""
    root = lifecycle_desk
    rows = [row for row in LEGACY if row[1] == "draft"][:drafts]
    paths = _make_tasks(root, rows)
    (root / "tests").mkdir(exist_ok=True)
    (root / "tests" / "test_gateway.py").write_text("def test_gateway():\n    assert True\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "incoherent drafts and their test")
    return root, sorted(Path(rel).stem for rel in paths), _git(root, "rev-parse", "HEAD")


def _resolved_by(root: Path, task_id: str, ref: str) -> int:
    return main(
        [
            "closeout",
            "resolved-by",
            "--root",
            str(root),
            "--task",
            task_id,
            "--reason",
            "work entered",
            "--ref",
            ref,
            "--test",
            "tests/test_gateway.py",
        ]
    )


def test_resolved_by_closes_the_only_invalid_task_and_the_store_checks(lifecycle_desk: Path, capsys) -> None:
    root, (task_id,), head = _resolved_by_desk(lifecycle_desk, 1)
    capsys.readouterr()

    rc = _resolved_by(root, task_id, head)
    out = capsys.readouterr()
    assert rc == 0, out.out + out.err
    message = _git(root, "log", "-1", "--format=%B")
    assert "Closeout-Mode: resolved-by" in message
    assert f"Task-Id: {task_id}" in message
    assert f"Closeout-Ref: {head}" in message
    assert "Closeout-Test: tests/test_gateway.py" in message
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert _git(root, "status", "--porcelain") == ""
    assert _sldb_check(root) == 0


def test_resolved_by_closes_two_invalid_tasks_one_after_the_other(lifecycle_desk: Path, capsys, sldb_cache) -> None:
    """The two invalid drafts of the same model: resolved-by closes one while the other is still
    invalid (sldb names it store/doc-invalid and goes on), then the other, and the store checks."""
    root, (first, second), head = _resolved_by_desk(lifecycle_desk, 2)
    sldb_cache(root)
    capsys.readouterr()

    assert _store_doc_invalid_paths(root) == {f"desk/tasks/{first}.md", f"desk/tasks/{second}.md"}
    assert _resolved_by(root, first, head) == 0, capsys.readouterr().out
    message = _git(root, "log", "-1", "--format=%B")
    assert "Closeout-Mode: resolved-by" in message
    assert f"Task-Id: {first}" in message
    assert not (root / "desk" / "tasks" / f"{first}.md").exists()
    assert _store_doc_invalid_paths(root) == {f"desk/tasks/{second}.md"}

    assert _resolved_by(root, second, head) == 0, capsys.readouterr().out
    assert not (root / "desk" / "tasks" / f"{second}.md").exists()
    assert _sldb_check(root) == 0


# ------------------------------------------------------------------ legacy frontmatter keys (checklists, routine)
#: The shape of marcado's pre-migration tasks (note 20261116-103216): routine, then checklists.
def _legacy_keys_block(task_id: str) -> str:
    return (
        f"routine: routine-{task_id}\n"
        "checklists:\n"
        f"- checklist-{task_id}-execution-ready\n"
        f"- checklist-{task_id}-closeout-ready\n"
    )


def _with_frontmatter_lines(path: Path, block: str) -> str:
    """Insert ``block`` before ``current_node:``, as marcado's tasks carry it; the new text."""
    text = path.read_text(encoding="utf-8")
    assert text.count("current_node: ritual-execution\n") == 1
    text = text.replace("current_node: ritual-execution\n", block + "current_node: ritual-execution\n")
    path.write_text(text, encoding="utf-8")
    return text


@pytest.fixture
def legacy_keys_desk(lifecycle_desk: Path) -> tuple[Path, dict[str, Path]]:
    """Three coherent drafts: two with marcado's legacy keys (one also with an undeclared key
    outside the closed list) and one untouched."""
    root = lifecycle_desk
    rows = [
        (title, "draft", "ritual-execution", [])
        for title in ("Pipeline base heredada", "Mixta heredada", "Sin claves heredadas")
    ]
    paths = {Path(rel).stem: path for rel, path in _make_tasks(root, rows).items()}
    _with_frontmatter_lines(paths["task-pipeline-base-heredada"], _legacy_keys_block("task-pipeline-base-heredada"))
    _with_frontmatter_lines(
        paths["task-mixta-heredada"], "owner: alguien\n" + _legacy_keys_block("task-mixta-heredada")
    )
    return root, paths


LEGACY_KEY_LINES = [
    "desk/tasks/task-mixta-heredada.md: legacy frontmatter key checklists",
    "desk/tasks/task-mixta-heredada.md: legacy frontmatter key routine",
    "desk/tasks/task-pipeline-base-heredada.md: legacy frontmatter key checklists",
    "desk/tasks/task-pipeline-base-heredada.md: legacy frontmatter key routine",
]
REMOVED_KEY_LINES = [
    "desk/tasks/task-mixta-heredada.md: removed checklists = "
    '["checklist-task-mixta-heredada-execution-ready","checklist-task-mixta-heredada-closeout-ready"]',
    'desk/tasks/task-mixta-heredada.md: removed routine = "routine-task-mixta-heredada"',
    "desk/tasks/task-pipeline-base-heredada.md: removed checklists = "
    '["checklist-task-pipeline-base-heredada-execution-ready","checklist-task-pipeline-base-heredada-closeout-ready"]',
    'desk/tasks/task-pipeline-base-heredada.md: removed routine = "routine-task-pipeline-base-heredada"',
]


def test_desk_update_dry_run_lists_each_legacy_frontmatter_key_and_writes_nothing(legacy_keys_desk, capsys) -> None:
    root, paths = legacy_keys_desk
    before = {name: path.read_text(encoding="utf-8") for name, path in paths.items()}
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "Desk is up to date." not in out
    block = "- Legacy task frontmatter keys to remove: 4 key(s)\n" + "".join(
        f"  - {line}\n" for line in LEGACY_KEY_LINES
    )
    assert block in out
    assert "owner" not in out  # the list of keys is closed
    assert {name: path.read_text(encoding="utf-8") for name, path in paths.items()} == before


def test_desk_update_apply_removes_only_the_legacy_keys_and_prints_their_previous_values(
    legacy_keys_desk, capsys
) -> None:
    root, paths = legacy_keys_desk
    before = {name: path.read_text(encoding="utf-8") for name, path in paths.items()}
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(root), "--apply"]) == 0
    out = capsys.readouterr().out
    assert out.startswith(
        "Removing legacy task frontmatter keys...\n" + "".join(f"- {line}\n" for line in REMOVED_KEY_LINES)
    )
    after = {name: path.read_text(encoding="utf-8") for name, path in paths.items()}
    assert after["task-sin-claves-heredadas"] == before["task-sin-claves-heredadas"]
    for name in ("task-pipeline-base-heredada", "task-mixta-heredada"):
        # Only the keys' lines go: the rest of the frontmatter and the body keep their text.
        removed = _legacy_keys_block(name).splitlines(keepends=True)
        assert after[name] == before[name].replace("".join(removed), "")
        assert "checklists" not in after[name] and "routine" not in after[name]
        extract_model_data(TaskDoc, after[name])
    assert "owner: alguien\n" in after["task-mixta-heredada"]

    assert main(["desk", "update", "--root", str(root)]) == 0
    assert "Desk is up to date." in capsys.readouterr().out
    assert main(["desk", "update", "--root", str(root), "--apply"]) == 0
    assert "Removing legacy task frontmatter keys" not in capsys.readouterr().out
    assert {name: path.read_text(encoding="utf-8") for name, path in paths.items()} == after


def test_supersede_closes_a_task_with_legacy_keys_without_rewriting_it(legacy_keys_desk, capsys) -> None:
    """marcado's reproduction: supersede used to refuse a task carrying checklists and routine
    because it rewrote the task's status first. The state machine leaves the task as it is (the
    closing commit deletes it), so a task with undeclared keys closes without desk update."""
    root, paths = legacy_keys_desk
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "legacy keys")

    for task_id in ("task-pipeline-base-heredada", "task-mixta-heredada"):
        head = _git(root, "rev-parse", "HEAD")
        capsys.readouterr()
        rc = main(
            ["closeout", "supersede", "--root", str(root), "--task", task_id, "--reason", "replaced", "--ref", head]
        )
        out = capsys.readouterr()
        assert rc == 0, out.out + out.err
        assert "does not declare" not in out.out + out.err
        assert not paths[task_id].exists()
        assert "Closeout-Mode: superseded" in _git(root, "log", "-1", "--format=%B")


def test_desk_update_does_not_touch_a_task_with_unreadable_frontmatter_and_removes_the_others(
    legacy_keys_desk, capsys
) -> None:
    root, paths = legacy_keys_desk
    broken = root / "desk" / "tasks" / "task-aaa-rota.md"
    broken_text = "---\nid: task-aaa-rota\nroutine: [sin cerrar\nchecklists:\n- x\n---\n\n# Rota\n"
    broken.write_text(broken_text, encoding="utf-8")
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "task-aaa-rota.md: legacy frontmatter key" not in out
    assert "- desk/tasks/task-aaa-rota.md: unreadable frontmatter" in out.replace("  - ", "- ")

    assert main(["desk", "update", "--root", str(root), "--apply"]) == 1
    out = capsys.readouterr().out
    assert out.startswith(
        "Removing legacy task frontmatter keys...\n" + "".join(f"- {line}\n" for line in REMOVED_KEY_LINES)
    )
    assert broken.read_text(encoding="utf-8") == broken_text
    assert "routine" not in paths["task-pipeline-base-heredada"].read_text(encoding="utf-8")


# ------------------------------------------------------------------ legacy operator history
def test_desk_migrate_migrates_an_inherited_operator_history_and_resolved_by_closes_it(
    lifecycle_desk: Path, capsys
) -> None:
    """La tarea de tutor_apoe: `ready_for_testing` en `ritual-closeout` con el último ítem del
    history como operador por tarea. Antes `desk migrate` la dejaba inválida y TaskDoc la
    rechazaba; tras migrar carga como `ready_for_closeout` lista para cerrar y
    `closeout resolved-by` la cierra por CLI."""
    from pydantic import ValidationError

    root = lifecycle_desk
    history = [
        "operator-task-herencia-operador-activate",
        "operator-task-herencia-operador-ready-for-testing",
    ]
    paths = _make_tasks(root, [("Herencia operador", "ready_for_testing", "ritual-closeout", history)])
    rel, path = next(iter(paths.items()))
    assert legacy_state_migration("ready_for_testing", "ritual-closeout", history) is not None
    with pytest.raises(ValidationError):
        extract_model_data(TaskDoc, path.read_text(encoding="utf-8"))
    capsys.readouterr()

    assert main(["desk", "migrate", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert f"- {rel}: history [{history[0]}, {history[1]}] -> [{history[0]}, task_hands_to_closeout]" in out
    assert f"- {rel}: status ready_for_testing -> ready_for_closeout" in out

    data = extract_model_data(TaskDoc, path.read_text(encoding="utf-8"))  # carga tras migrar
    assert data["status"] == "ready_for_closeout"
    assert data["current_node"] == "ritual-closeout"
    assert data["history"] == [history[0], "task_hands_to_closeout"]

    (root / "tests").mkdir(exist_ok=True)
    (root / "tests" / "test_gateway.py").write_text("def test_gateway():\n    assert True\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "migrated operator history and its test")
    head = _git(root, "rev-parse", "HEAD")
    capsys.readouterr()

    rc = _resolved_by(root, path.stem, head)
    out = capsys.readouterr()
    assert rc == 0, out.out + out.err
    assert "Closeout-Mode: resolved-by" in _git(root, "log", "-1", "--format=%B")
    assert not path.exists()
