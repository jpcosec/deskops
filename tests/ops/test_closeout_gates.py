"""The closeout graph and the lifecycle transitions read from sldb.

`build_closeout_graph_context` reads sldb's project graph of the desk (GD21). These tests
run the closeout gate over temporary desks that exercise each case it distinguishes. The
frozen full-scan extractors (`tests/graph_oracle_v1`) were compared with the project graph
over the real desk of this repository and removed by CC33c once they matched (neighbors and
missing, as sets). `lifecycle.transitions_from` reads the desk's own store;
`tests/closeout_graph_oracle.py` keeps the linked-index reading it replaced, and the
transitions must be the same.
"""

from __future__ import annotations

import contextlib
import io
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from deskops.core import lifecycle
from deskops.operations import DeskopsOperations
from tests.closeout_graph_oracle import transitions_from_v1

ATOM = "atom-closeout-graph-equivalence"
GUARD_TEST = "tests/test_skill_cli_drift.py"
CHANGED_SKILL = ".pi/skills/use-deskops/SKILL.md"

# task id -> changed files. Together they cover: a file covered by a valid
# materialization (source and test targets), a file whose only materialization is
# invalid, a file with no materialization, a changed document that declares atoms, a
# changed atom, a skill file covered through a guard test, and a path outside the repo.
TASKS: dict[str, list[str]] = {
    "task-valid-materialization": ["deskops/covered.py", "tests/test_covered.py"],
    "task-invalid-materialization": ["deskops/covered_by_invalid.py"],
    "task-no-materialization": ["deskops/uncovered.py", "docs/notes.md"],
    "task-changed-documents": [
        "desk/tasks/task-valid-materialization.md",
        f"desk/atoms/{ATOM}.md",
        "docs/design.md",
    ],
    "task-skill-guard": [CHANGED_SKILL],
    "task-mixed": ["deskops/covered.py", "deskops/uncovered.py", "../outside.py", "config/app-config.yaml"],
}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _git(root: Path, *argv: str) -> str:
    result = subprocess.run(["git", *argv], cwd=root, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def _materialization(name: str, atoms: list[str], target_kind: str, target: str) -> str:
    return (
        "---\n"
        + yaml.safe_dump(
            {
                "id": name,
                "title": name.replace("-", " "),
                "source_atoms": atoms,
                "target_kind": target_kind,
                "target_identity": target,
                "validation": [f"python -m pytest {GUARD_TEST} -q"],
                "tags": [],
            },
            sort_keys=False,
        )
        + f"---\n\n# {name}\n\n## Intent\n\nCover {target}.\n"
    )


def _task(task_id: str, files: list[str], atoms: list[str]) -> str:
    front = {
        "id": task_id,
        "status": "active",
        "current_node": "ritual-testing",
        "history": ["task_hands_to_testing"],
        "references": [GUARD_TEST],
        "depends_on": [],
        "pills": [],
        "atoms": atoms,
        "files": files,
        "task_type": "code",
        "closeout_evidence": ["tests", "commit", "atom", "materialization"],
        "tags": [],
    }
    return (
        "---\n"
        + yaml.safe_dump(front, sort_keys=False)
        + f"---\n\n# {task_id}\n\n## Rationale\n\nEquivalence.\n\n## Goal\n\nSame answers.\n\n"
        "## Related atoms\n\n"
        f"- {ATOM}\n- atom-that-does-not-exist\n\n"
        "## Implementation Path\n\nTouch deskops/covered.py and tests/test_covered.py.\n\n"
        "## Validation\n\n- pytest\n\n## Done When\n\nDone.\n"
    )


def _populate(root: Path) -> None:
    """The shared desk content: atom, materializations (valid and invalid), sources, tasks."""
    _write(
        root / "desk" / "atoms" / f"{ATOM}.md",
        f"---\nid: {ATOM}\ntitle: Equivalence atom\nfive_wh_one_plus: what\ntags: []\n---\n\n"
        "# Equivalence atom\n\n## Answer\n\nThe closeout graph reads what it needs.\n",
    )
    _write(root / "deskops" / "covered.py", "COVERED = 1\n")
    _write(root / "deskops" / "covered_by_invalid.py", "INVALID = 1\n")
    _write(root / "deskops" / "uncovered.py", "UNCOVERED = 1\n")
    _write(root / "tests" / "test_covered.py", "def test_covered() -> None:\n    assert True\n")
    _write(
        root / GUARD_TEST,
        'SKILL_TREES = (".pi/skills", ".agents/skills", ".opencode/skills")\nSKILL_FILE = "SKILL.md"\n',
    )
    _write(root / CHANGED_SKILL, "# Use deskops\n")
    _write(root / "config" / "app-config.yaml", "key: value\n")
    _write(root / "runs" / "subagents" / "run-1" / "registry.json", "{}\n")
    _write(root / "runs" / "subagents" / "run-1" / "summary.md", "# Run\n")
    _write(root / "docs" / "notes.md", "# Notes\n\nPlain notes.\n")
    _write(
        root / "docs" / "design.md",
        f"---\ntitle: Design\natoms:\n- {ATOM}\n---\n\n# Design\n\n## Related atoms\n\n- {ATOM}\n",
    )
    materializations = root / "desk" / "materializations"
    _write(
        materializations / "materialization-covered-source.md",
        _materialization("materialization-covered-source", [ATOM], "source_file", "deskops/covered.py"),
    )
    _write(
        materializations / "materialization-covered-test.md",
        _materialization("materialization-covered-test", [ATOM], "test_file", "tests/test_covered.py"),
    )
    _write(
        materializations / "materialization-guard-test.md",
        _materialization("materialization-guard-test", [ATOM], "test_file", GUARD_TEST),
    )
    # Invalid: one of its source atoms does not exist.
    _write(
        materializations / "materialization-broken-atom.md",
        _materialization(
            "materialization-broken-atom",
            [ATOM, "atom-missing-from-the-desk"],
            "source_file",
            "deskops/covered_by_invalid.py",
        ),
    )
    # Invalid: its target is not a file of the repository.
    _write(
        materializations / "materialization-missing-target.md",
        _materialization("materialization-missing-target", [ATOM], "source_file", "deskops/gone.py"),
    )
    for task_id, files in TASKS.items():
        _write(root / "desk" / "tasks" / f"{task_id}.md", _task(task_id, files, [ATOM]))


def _commit(root: Path) -> None:
    _git(root, "add", "--", "deskops", "tests", "docs", "config", ".pi")
    _git(root, "commit", "-q", "-m", "work")
    sha = _git(root, "rev-parse", "--short", "HEAD")
    for task_id, _files in TASKS.items():
        path = root / "desk" / "tasks" / f"{task_id}.md"
        text = path.read_text(encoding="utf-8").replace(f"- {GUARD_TEST}\n", f"- {GUARD_TEST}\n- '{sha}'\n", 1)
        path.write_text(text, encoding="utf-8")


@pytest.fixture
def bare_desk(tmp_path: Path) -> Path:
    """A repository with a desk and no sldb store: every document is read locally."""
    root = tmp_path / "bare"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "commit", "--allow-empty", "-q", "-m", "seed")
    _populate(root)
    _commit(root)
    return root


@pytest.fixture
def store_desk(lifecycle_desk: Path) -> Path:
    """An initialized desk whose store tracks the atom, the tasks and the materializations."""
    from sldb.api import track_document_file

    root = lifecycle_desk
    _populate(root)
    _commit(root)
    pythonpath = str(Path(__file__).resolve().parents[2])
    track_document_file(
        root / ".sldb", "AtomDoc", root / "desk" / "atoms" / f"{ATOM}.md", name=ATOM, pythonpath=pythonpath, force=True
    )
    for path in sorted((root / "desk" / "materializations").glob("materialization-*.md")):
        track_document_file(
            root / ".sldb", "MaterializationContractDoc", path, name=path.stem, pythonpath=pythonpath, force=True
        )
    for task_id in TASKS:
        track_document_file(
            root / ".sldb",
            "TaskDoc",
            root / "desk" / "tasks" / f"{task_id}.md",
            name=task_id,
            pythonpath=pythonpath,
            force=True,
        )
    return root


@pytest.mark.parametrize("desk", ["bare_desk", "store_desk"])
def test_closeout_reports_cover_each_gate_case(desk: str, request: pytest.FixtureRequest) -> None:
    root: Path = request.getfixturevalue(desk)
    reports = {
        task_id: DeskopsOperations(root).verify_task_closeout(task_id)["gates"]["atom_or_materialization_link"]
        for task_id in TASKS
    }

    # The desk exercises each case the gate distinguishes.
    valid = reports["task-valid-materialization"]
    assert valid["ok"] is True
    assert "materialization:materialization:materialization-covered-source->deskops/covered.py" in valid["evidence"]
    invalid = reports["task-invalid-materialization"]
    assert invalid["ok"] is False
    assert [f["code"] for f in invalid["findings"]] == ["missing_changed_file_link"]
    absent = reports["task-no-materialization"]
    assert {f["path"] for f in absent["findings"]} == {"deskops/uncovered.py", "docs/notes.md"}
    assert any(item.startswith("graph:") for item in reports["task-changed-documents"]["evidence"])
    # The task's `atoms` field counts as atom evidence, ahead of the changed-file links.
    assert reports["task-skill-guard"]["evidence"] == [ATOM, f"guard-test:{GUARD_TEST} -> {CHANGED_SKILL}"]
    assert any(f["code"] == "changed_file_missing" for f in reports["task-mixed"]["findings"])

    context = DeskopsOperations(root).closeout_gates.build_closeout_graph_context()
    assert context.invalid_materializations == {
        "materialization:materialization-broken-atom",
        "materialization:materialization-missing-target",
    }


@pytest.mark.parametrize("desk", ["bare_desk", "store_desk"])
def test_task_atoms_field_satisfies_the_link_gate(desk: str, request: pytest.FixtureRequest) -> None:
    """A task with `atoms` and no atom reference passes the link gate; one with neither fails."""
    root: Path = request.getfixturevalue(desk)
    _write(root / "desk" / "tasks" / "task-atoms-field.md", _task("task-atoms-field", [], [ATOM]))
    _write(root / "desk" / "tasks" / "task-no-atoms.md", _task("task-no-atoms", [], []))
    if desk == "store_desk":
        from sldb.api import track_document_file

        pythonpath = str(Path(__file__).resolve().parents[2])
        for task_id in ("task-atoms-field", "task-no-atoms"):
            path = root / "desk" / "tasks" / f"{task_id}.md"
            track_document_file(root / ".sldb", "TaskDoc", path, name=task_id, pythonpath=pythonpath, force=True)
    operations = DeskopsOperations(root)

    with_atoms = operations.verify_task_closeout("task-atoms-field")["gates"]["atom_or_materialization_link"]
    assert with_atoms["ok"] is True
    assert with_atoms["evidence"] == [ATOM]

    without = operations.verify_task_closeout("task-no-atoms")["gates"]["atom_or_materialization_link"]
    assert without["ok"] is False
    assert [f["code"] for f in without["findings"]] == ["missing_atom_or_materialization_link"]


def _lifecycle_nodes() -> list[str]:
    return sorted(set(lifecycle.lifecycle_nodes()) | {"ritual-unknown"})


def test_transitions_match_the_linked_index(lifecycle_desk: Path, tmp_path: Path) -> None:
    """Reading the desk's own store gives the transitions the linked composition gave,
    also when the desk links another store that carries a lifecycle graph of its own."""
    from sldb.api import link_store

    for node in _lifecycle_nodes():
        assert lifecycle.transitions_from(lifecycle_desk, node) == transitions_from_v1(lifecycle_desk, node), node

    other = tmp_path / "other"
    shutil.copytree(lifecycle_desk, other)
    with contextlib.redirect_stdout(io.StringIO()):
        link_store(lifecycle_desk / ".sldb", other / ".sldb", name="other")
    for node in _lifecycle_nodes():
        assert lifecycle.transitions_from(lifecycle_desk, node) == transitions_from_v1(lifecycle_desk, node), node
    assert lifecycle.transitions_from(lifecycle_desk, "ritual-testing")
    manual = lifecycle.transitions_from(lifecycle_desk, "ritual-testing", manual=True)
    assert manual
    assert manual == transitions_from_v1(lifecycle_desk, "ritual-testing", manual=True)
    assert all(t.manual for t in manual)
    assert not any(t.manual for t in lifecycle.transitions_from(lifecycle_desk, "ritual-testing"))


# ---------------------------------------------------------------- <repo-id>:<sha> commit evidence
# A reference qualified by a repository the desk's own registry does not list resolves the
# repo-id in the ecosystem registry (the one `message send --to` falls back to). The
# ecosystem registry is always a sandbox: DESKOPS_ECOSYSTEM_REGISTRY under tmp_path.

ECO_ID = "infra"


def _register(registry_dir: Path, repo_id: str, repo_path: str, *, name: str | None = None) -> None:
    from sldb.runtime.validation import render_model_markdown

    from deskops.core.models import RepositoryDoc

    payload = {
        "id": repo_id,
        "name": repo_id,
        "path": repo_path,
        "status": "active",
        "description": f"Repository for {repo_id}.",
        "tags": [],
    }
    _write(registry_dir / f"repo-{name or repo_id}.md", render_model_markdown(RepositoryDoc, payload) + "\n")


def _repo_with_commit(root: Path, label: str) -> str:
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "-c", "user.email=t@example.com", "-c", "user.name=T", "commit", "--allow-empty", "-q", "-m", label)
    return _git(root, "rev-parse", "HEAD")


def _commit_task(root: Path, references: list[str]) -> None:
    front = {
        "id": "task-xrepo",
        "status": "active",
        "current_node": "ritual-testing",
        "history": ["task_hands_to_testing"],
        "references": references,
        "depends_on": [],
        "pills": [],
        "atoms": [],
        "files": [],
        "task_type": "code",
        "closeout_evidence": ["commit"],
        "tags": [],
    }
    _write(
        root / "desk" / "tasks" / "task-xrepo.md",
        "---\n" + yaml.safe_dump(front, sort_keys=False) + "---\n\n# task-xrepo\n\n## Goal\n\nCite another repo.\n",
    )


@pytest.fixture
def xrepo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    """A desk without registry of its own, another repo listed only by the sandbox ecosystem registry."""
    desk = tmp_path / "desk-repo"
    _repo_with_commit(desk, "desk seed")
    other = tmp_path / "infra"
    work = _repo_with_commit(other, "infra work")
    registry = tmp_path / "eco" / "desk" / "registry"
    _register(registry, ECO_ID, str(other))
    monkeypatch.setenv("DESKOPS_ECOSYSTEM_REGISTRY", str(registry))
    return {"desk": desk, "other": other, "work": work, "registry": registry, "tmp": tmp_path}


def _commit_gate(desk: Path, references: list[str]) -> dict[str, object]:
    _commit_task(desk, references)
    return DeskopsOperations(desk).verify_task_closeout("task-xrepo")["gates"]["commit"]


def test_commit_evidence_resolves_a_repo_id_only_the_ecosystem_registry_lists(xrepo: dict[str, object]) -> None:
    desk, work = xrepo["desk"], str(xrepo["work"])
    assert isinstance(desk, Path)
    assert not (desk / "desk" / "registry").exists()
    ref = f"{ECO_ID}:{work[:10]}"

    gate = _commit_gate(desk, [ref])

    assert gate["ok"] is True
    assert gate["evidence"] == [ref]
    # The evidence receipt records the full id, qualified by the repository.
    operations = DeskopsOperations(desk)
    qualified = operations.closure._verify_repository_references([ref])
    assert qualified.full_commit_sha(ref, operations.closeout_gates) == f"{ECO_ID}:{work}"


@pytest.mark.parametrize("case", ["missing-sha", "unknown-repo-id", "desk-sha-qualified-by-other"])
def test_commit_evidence_that_does_not_resolve_does_not_count(xrepo: dict[str, object], case: str) -> None:
    desk = xrepo["desk"]
    assert isinstance(desk, Path)
    ref = {
        "missing-sha": f"{ECO_ID}:{'0' * 40}",
        "unknown-repo-id": f"nope:{xrepo['work']}",
        "desk-sha-qualified-by-other": f"{ECO_ID}:{_git(desk, 'rev-parse', 'HEAD')}",
    }[case]

    gate = _commit_gate(desk, [ref])

    assert gate["ok"] is False
    assert gate["evidence"] == []
    assert [f["code"] for f in gate["findings"]] == ["missing_commit_evidence"]


def test_commit_evidence_with_an_ambiguous_ecosystem_repo_id_does_not_count(xrepo: dict[str, object]) -> None:
    desk, registry = xrepo["desk"], xrepo["registry"]
    assert isinstance(desk, Path) and isinstance(registry, Path)
    _register(registry, ECO_ID, str(xrepo["tmp"]), name=f"{ECO_ID}-copy")

    gate = _commit_gate(desk, [f"{ECO_ID}:{xrepo['work']}"])

    assert gate["ok"] is False
    assert gate["evidence"] == []


def test_commit_evidence_prefers_the_desk_registry_over_the_ecosystem(xrepo: dict[str, object]) -> None:
    desk, tmp = xrepo["desk"], xrepo["tmp"]
    assert isinstance(desk, Path) and isinstance(tmp, Path)
    local_other = tmp / "infra-local"
    local_work = _repo_with_commit(local_other, "local infra work")
    _register(desk / "desk" / "registry", ECO_ID, str(local_other))

    assert _commit_gate(desk, [f"{ECO_ID}:{local_work}"])["ok"] is True
    assert _commit_gate(desk, [f"{ECO_ID}:{xrepo['work']}"])["ok"] is False


def test_self_reference_is_not_document_evidence(tmp_path: Path) -> None:
    # N11 (document form): a task referencing its own file must not count it as
    # document evidence; the task bundle under desk/tasks/ is excluded.
    from deskops.core.closeout_gates import CloseoutGatesService

    _write(tmp_path / "desk" / "tasks" / "task-x.md", "# X\n")
    gate = CloseoutGatesService(tmp_path)

    assert gate.reference_points_to_document("desk/tasks/task-x.md") is False
    evidence = gate.closeout_reference_evidence(
        {"references": ["desk/tasks/task-x.md"], "files": [], "atoms": []},
        points_to_atom=lambda reference: False,
        points_to_routed_follow_up=lambda reference: False,
        points_to_commit=lambda reference: False,
    )
    assert evidence["document"] == []
    assert all(not kinds for kinds in evidence.values())


def test_commit_evidence_of_an_ecosystem_repo_missing_on_this_machine_is_not_found(
    xrepo: dict[str, object],
) -> None:
    desk, registry, tmp = xrepo["desk"], xrepo["registry"], xrepo["tmp"]
    assert isinstance(desk, Path) and isinstance(registry, Path) and isinstance(tmp, Path)
    gone = tmp / "gone"
    _register(registry, "gone", str(gone))

    gate = _commit_gate(desk, [f"gone:{xrepo['work']}"])

    assert gate["ok"] is False
    assert gate["findings"] == [
        {"code": "missing_commit_evidence", "message": "No resolvable commit reference found."},
        {
            "code": "registered_repository_missing",
            "message": f"Registered repository gone is not at {gone.resolve()} on this machine.",
        },
    ]
