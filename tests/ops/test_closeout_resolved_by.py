"""``deskops closeout resolved-by``: close a task whose work already entered the history."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from deskops.core.closure import ClosureService
from deskops.operations import DeskopsOperations
from deskops.surfaces.cli.main import main

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PR_URL = "https://github.com/example/repo/pull/42"
TEST_REF = "tests/test_thing.py"


def _git(root: Path, *argv: str) -> str:
    result = subprocess.run(["git", *argv], cwd=root, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


BOARD = """---
id: board-tasks
scope: desk
tasks:
- desk/tasks/task-x.md
pills: []
rituals: []
tags: []
---

# Repo Board

## Purpose

Route the active task.

## Notes

No additional notes.

## Task Details
"""


def _task(files: list[str]) -> str:
    files_yaml = "files: []" if not files else "files:\n" + "".join(f"- {entry}\n" for entry in files).rstrip("\n")
    return f"""---
id: task-x
status: active
summary: ''
tags: []
current_node: ritual-testing
history:
- task_hands_to_testing
references: []
depends_on: []
pills: []
{files_yaml}
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Task X

## Rationale

The work entered main through a PR before the closeout.

## Goal

Close it honestly.

## Scope

Stay scoped.

## Implementation Path

Already merged.

## Validation

- pytest

## Done When

Closed.
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A git repo whose history already holds the task's work and its test."""
    return _make_repo(tmp_path / "repo")


def _make_repo(root: Path, task_text: str | None = None) -> Path:
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")
    _write(root / ".gitignore", ".deskops.log\n")
    _write(root / "pkg" / "thing.py", "VALUE = 1\n")
    _write(root / "pkg" / "other.py", "def test_other():\n    assert True\n")
    _write(root / TEST_REF, "def test_thing():\n    assert True\n")
    _write(root / "checks" / "check_thing.py", "def test_check():\n    assert True\n")
    _git(root, "add", ".gitignore", "pkg", "tests", "checks")
    _git(root, "commit", "-q", "-m", "work merged through the PR")
    _write(root / "desk" / "tasks" / "Board.md", BOARD)
    _write(root / "desk" / "tasks" / "task-x.md", task_text or _task(["pkg/thing.py", "checks/check_thing.py"]))
    _git(root, "add", "desk/tasks")
    _git(root, "commit", "-q", "-m", "add task and board")
    return root


def _work_commit(root: Path) -> str:
    return _git(root, "rev-parse", "HEAD~1")


def _resolved_by(root: Path, *argv: str) -> int:
    return main(["closeout", "resolved-by", "--root", str(root), "--task", "task-x", *argv])


def _snapshot(root: Path) -> tuple[str, str, str]:
    """sha256 over desk/ (paths and bytes), git status and HEAD."""
    digest = hashlib.sha256()
    for path in sorted(p for p in (root / "desk").rglob("*") if p.is_file()):
        digest.update(path.relative_to(root).as_posix().encode("utf-8") + b"\0")
        digest.update(path.read_bytes() + b"\0")
    status = _git(root, "status", "--porcelain", "--untracked-files=all")
    return digest.hexdigest(), status, _git(root, "rev-parse", "HEAD")


def _capture_task_before_close(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Record the task file as the closing commit sees it, before it is removed."""
    seen: dict[str, str] = {}
    original = ClosureService._close

    def spy(self: ClosureService, task_id: str, **kwargs):  # type: ignore[no-untyped-def]
        seen["task"] = self._task_path(task_id).read_text(encoding="utf-8")
        seen["route"] = kwargs["route"]
        return original(self, task_id, **kwargs)

    monkeypatch.setattr(ClosureService, "_close", spy)
    return seen


def test_resolved_by_closes_with_an_ancestor_commit_and_an_accepted_test(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = _capture_task_before_close(monkeypatch)
    ref = _work_commit(repo)
    head_before = _git(repo, "rev-parse", "HEAD")

    rc = _resolved_by(repo, "--reason", "Merged through PR 42", "--ref", ref, "--test", TEST_REF)

    out = capsys.readouterr().out
    assert rc == 0, out
    assert "resolved-by mode: Merged through PR 42" in out
    assert f"Closing commit {_git(repo, 'rev-parse', 'HEAD')[:12]} made in resolved-by mode" in out

    assert seen["route"] == "resolved-by"
    # The task closes as it is: the closing commit deletes it, and its trailers record the mode;
    # the state machine (TaskDoc.__state_machine__) moves it only by an edge of the graph.
    assert "status: active" in seen["task"]
    assert "- resolved-by" not in seen["task"]

    assert _git(repo, "rev-parse", "HEAD~1") == head_before
    message = _git(repo, "log", "-1", "--format=%B")
    assert message.splitlines()[0] == "closeout: task-x"
    assert "Task-Id: task-x" in message
    assert "Closeout-Mode: resolved-by" in message
    assert "Closeout-Reason: Merged through PR 42" in message
    assert f"Closeout-Ref: {ref}" in message
    assert f"Closeout-Test: {TEST_REF}" in message
    assert _git(repo, "log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)") == "resolved-by"

    assert not (repo / "desk" / "tasks" / "task-x.md").exists()
    from deskops.core.doc_access import board_task_refs

    assert "desk/tasks/task-x.md" not in board_task_refs(repo)
    assert _git(repo, "status", "--porcelain") == ""

    entry = json.loads((repo / "runs" / "subagents" / "index.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert entry == {
        "task_id": "task-x",
        "run_id": None,
        "run_dir": None,
        "commit": None,
        "session_sha256": None,
        "mode": "resolved-by",
    }
    assert sorted(_git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()) == [
        "desk/tasks/Board.md",
        "desk/tasks/task-x.md",
        "runs/subagents/index.jsonl",
    ]


def test_resolved_by_accepts_a_pr_url_as_an_additional_ref(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ref = _work_commit(repo)

    rc = _resolved_by(repo, "--reason", "Merged through PR 42", "--ref", ref, "--ref", PR_URL, "--test", TEST_REF)

    assert rc == 0, capsys.readouterr().out
    message = _git(repo, "log", "-1", "--format=%B")
    assert f"Closeout-Ref: {ref}" in message
    assert f"Closeout-Ref: {PR_URL}" in message
    refs = _git(repo, "log", "-1", "--format=%(trailers:key=Closeout-Ref,valueonly)").splitlines()
    assert refs == [ref, PR_URL]


def test_resolved_by_accepts_a_test_declared_in_the_task_files_and_several_tests(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = _resolved_by(
        repo,
        "--reason",
        "Merged through PR 42",
        "--ref",
        _work_commit(repo),
        "--test",
        TEST_REF,
        "--test",
        "checks/check_thing.py",
    )

    assert rc == 0, capsys.readouterr().out
    tests = _git(repo, "log", "-1", "--format=%(trailers:key=Closeout-Test,valueonly)").splitlines()
    assert tests == [TEST_REF, "checks/check_thing.py"]


def test_resolved_by_passes_paths_and_message_to_the_closing_commit(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(repo / "notes.txt", "closing note\n")

    rc = _resolved_by(
        repo,
        "--reason",
        "Merged through PR 42",
        "--ref",
        _work_commit(repo),
        "--test",
        TEST_REF,
        "--message",
        "closeout: work merged in PR 42",
        "--paths",
        "notes.txt",
    )

    assert rc == 0, capsys.readouterr().out
    assert _git(repo, "log", "-1", "--format=%s") == "closeout: work merged in PR 42"
    assert "notes.txt" in _git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert _git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        pytest.param(
            ["--reason", "Merged", "--ref", PR_URL, "--test", TEST_REF],
            "at least one --ref naming a commit",
            id="no-commit-ref-only-url",
        ),
        pytest.param(
            ["--reason", "Merged", "--ref", "{commit}", "--ref", "desk/tasks/Board.md", "--test", TEST_REF],
            "Unresolvable --ref: desk/tasks/Board.md",
            id="ref-is-a-path-not-commit-or-url",
        ),
        pytest.param(
            ["--reason", "Merged", "--ref", "not-a-ref", "--test", TEST_REF],
            "Unresolvable --ref: not-a-ref",
            id="ref-is-neither-commit-nor-url",
        ),
        pytest.param(
            ["--reason", "Merged", "--ref", "0" * 40, "--test", TEST_REF],
            "Unresolvable --ref",
            id="ref-is-an-unknown-commit",
        ),
        pytest.param(
            ["--reason", "Merged", "--ref", "{commit}", "--test", "tests/test_missing.py"],
            "Unresolvable --test: tests/test_missing.py",
            id="test-does-not-exist",
        ),
        pytest.param(
            ["--reason", "Merged", "--ref", "{commit}", "--test", "pkg/other.py"],
            "Unresolvable --test: pkg/other.py",
            id="test-is-not-a-test-location",
        ),
        pytest.param(
            ["--reason", "Merged", "--ref", "{commit}", "--test", TEST_REF, "--test", "tests/test_missing.py"],
            "Unresolvable --test: tests/test_missing.py",
            id="one-test-does-not-exist",
        ),
        pytest.param(
            ["--reason", "   ", "--ref", "{commit}", "--test", TEST_REF],
            "Resolved-by needs a non-empty --reason",
            id="blank-reason",
        ),
    ],
)
def test_resolved_by_refuses_and_writes_nothing(
    repo: Path, capsys: pytest.CaptureFixture[str], argv: list[str], expected: str
) -> None:
    commit = _work_commit(repo)
    argv = [commit if item == "{commit}" else item for item in argv]
    before = _snapshot(repo)

    rc = _resolved_by(repo, *argv)

    assert rc == 1
    assert expected in capsys.readouterr().out
    assert _snapshot(repo) == before
    assert not (repo / "runs").exists()


@pytest.mark.parametrize(
    ("argv", "flag"),
    [
        pytest.param(["--ref", "{commit}", "--test", TEST_REF], "--reason", id="no-reason"),
        pytest.param(["--reason", "Merged", "--test", TEST_REF], "--ref", id="no-ref"),
        pytest.param(["--reason", "Merged", "--ref", "{commit}"], "--test", id="no-test"),
    ],
)
def test_resolved_by_requires_reason_ref_and_test_flags(
    repo: Path, capsys: pytest.CaptureFixture[str], argv: list[str], flag: str
) -> None:
    commit = _work_commit(repo)
    argv = [commit if item == "{commit}" else item for item in argv]
    before = _snapshot(repo)

    rc = _resolved_by(repo, *argv)

    assert rc == 2
    assert flag in capsys.readouterr().err
    assert _snapshot(repo) == before


@pytest.mark.parametrize(
    ("refs", "tests", "expected"),
    [
        pytest.param(None, [TEST_REF], "at least one --ref naming a commit", id="service-no-refs"),
        pytest.param(["{commit}"], None, "at least one --test", id="service-no-tests"),
        pytest.param(["{commit}"], ["  "], "at least one --test", id="service-blank-test"),
    ],
)
def test_resolved_by_service_refuses_missing_evidence_and_writes_nothing(
    repo: Path, refs: list[str] | None, tests: list[str] | None, expected: str
) -> None:
    commit = _work_commit(repo)
    refs = None if refs is None else [commit if item == "{commit}" else item for item in refs]
    before = _snapshot(repo)

    outcome = ClosureService(repo, DeskopsOperations(repo)).close_resolved_by(
        "task-x", reason="Merged", refs=refs, tests=tests
    )

    assert outcome.exit_code == 1
    assert any(expected in line for line in outcome.messages)
    assert _snapshot(repo) == before


def test_resolved_by_refuses_an_unknown_task_and_writes_nothing(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    before = _snapshot(repo)

    rc = main(
        [
            "closeout",
            "resolved-by",
            "--root",
            str(repo),
            "--task",
            "task-missing",
            "--reason",
            "Merged",
            "--ref",
            _work_commit(repo),
            "--test",
            TEST_REF,
        ]
    )

    assert rc == 1
    assert "Task not found: task-missing" in capsys.readouterr().out
    assert _snapshot(repo) == before


def _incoherent_task(files: list[str]) -> str:
    """A legacy draft the model rejects: its history already handed it to closeout."""
    text = _task(files)
    return (
        text.replace("status: active\n", "status: draft\n")
        .replace("current_node: ritual-testing\n", "current_node: ritual-closeout\n")
        .replace("history:\n- task_hands_to_testing\n", "history:\n- task_hands_to_testing\n- task_hands_to_closeout\n")
    )


def _close_and_describe(root: Path, seen: dict[str, str]) -> dict[str, object]:
    """Close task-x by resolved-by and describe the closing commit, independent of the repo's hashes."""
    ref = _work_commit(root)
    rc = _resolved_by(root, "--reason", "Merged through PR 42", "--ref", ref, "--test", "checks/check_thing.py")
    return {
        "rc": rc,
        "message": _git(root, "log", "-1", "--format=%B").replace(ref, "<ref>"),
        "files": sorted(_git(root, "show", "--name-only", "--format=", "HEAD").splitlines()),
        "status": _git(root, "status", "--porcelain"),
        "index": (root / "runs" / "subagents" / "index.jsonl").read_text(encoding="utf-8").splitlines()[-1],
        "task_status": yaml.safe_load(seen["task"].split("---\n")[1])["status"],
        "history": yaml.safe_load(seen["task"].split("---\n")[1])["history"],
    }


def test_resolved_by_closes_a_task_the_model_rejects_like_a_valid_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A legacy draft after task_hands_to_closeout is read from its frontmatter, as supersede
    does: the tests gate uses its declared files, and the closing commit, its trailers, the
    board, and the index entry equal those of a valid task (no store)."""
    files = ["pkg/thing.py", "checks/check_thing.py"]
    from deskops.core import doc_access
    from deskops.core.models import TaskDoc

    invalid = _make_repo(tmp_path / "invalid", _incoherent_task(files))
    with pytest.raises(Exception, match="lifecycle is inconsistent"):
        doc_access.read_doc(invalid / "desk" / "tasks" / "task-x.md", TaskDoc)
    valid = _make_repo(tmp_path / "valid", _task(files))

    seen = _capture_task_before_close(monkeypatch)
    got = _close_and_describe(invalid, seen)
    assert got["rc"] == 0, capsys.readouterr().out
    expected = _close_and_describe(valid, seen)
    assert expected["rc"] == 0, capsys.readouterr().out

    # The history differs only by the legacy event the invalid task carried.
    assert expected["history"] == ["task_hands_to_testing"]
    # Each closes as it is (the state is not written): only its own status and history differ.
    assert {k: v for k, v in got.items() if k not in {"history", "task_status"}} == {
        k: v for k, v in expected.items() if k not in {"history", "task_status"}
    }
    assert (got["task_status"], expected["task_status"]) == ("draft", "active")
    assert got["history"] == ["task_hands_to_testing", "task_hands_to_closeout"]
    assert "Closeout-Mode: resolved-by" in str(got["message"])
    assert "Closeout-Test: checks/check_thing.py" in str(got["message"])
    assert got["status"] == ""
    assert not (invalid / "desk" / "tasks" / "task-x.md").exists()


# ---------------------------------------------------------------- --ref <repo-id>:<sha> from the ecosystem registry
# A desk with no registry of its own cites a commit of a repo only the ecosystem registry
# lists (a sandbox: DESKOPS_ECOSYSTEM_REGISTRY under tmp_path). Only --ref resolves through
# the ecosystem registry; --test keeps reading the desk's registry alone.


def _register(registry_dir: Path, repo_id: str, repo_path: str) -> None:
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
    _write(registry_dir / f"repo-{repo_id}.md", render_model_markdown(RepositoryDoc, payload) + "\n")


@pytest.fixture
def eco_other(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    """Another repo with a commit, listed only by the sandbox ecosystem registry as ``infra``."""
    other = tmp_path / "infra"
    other.mkdir()
    _git(other, "init", "-q")
    _write(other / "tests" / "test_infra.py", "def test_infra():\n    assert True\n")
    _git(other, "add", "tests")
    _git(other, "-c", "user.email=t@example.com", "-c", "user.name=T", "commit", "-q", "-m", "infra work")
    registry = tmp_path / "eco" / "desk" / "registry"
    _register(registry, "infra", str(other))
    _register(registry, "gone", str(tmp_path / "gone"))
    monkeypatch.setenv("DESKOPS_ECOSYSTEM_REGISTRY", str(registry))
    return {"other": other, "work": _git(other, "rev-parse", "HEAD"), "gone": tmp_path / "gone"}


def test_resolved_by_ref_resolves_a_repo_id_only_the_ecosystem_registry_lists(
    repo: Path, eco_other: dict[str, object], capsys: pytest.CaptureFixture[str]
) -> None:
    assert not (repo / "desk" / "registry").exists()
    ref = f"infra:{str(eco_other['work'])[:10]}"

    rc = _resolved_by(repo, "--reason", "Merged in infra", "--ref", ref, "--test", TEST_REF)

    out = capsys.readouterr().out
    assert rc == 0, out
    assert _git(repo, "log", "-1", "--format=%(trailers:key=Closeout-Ref,valueonly)") == ref
    assert not (repo / "desk" / "tasks" / "task-x.md").exists()
    assert _git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize("case", ["missing-sha", "unknown-repo-id"])
def test_resolved_by_ref_from_the_ecosystem_that_does_not_resolve_refuses(
    repo: Path, eco_other: dict[str, object], capsys: pytest.CaptureFixture[str], case: str
) -> None:
    ref = {"missing-sha": f"infra:{'0' * 40}", "unknown-repo-id": f"nope:{eco_other['work']}"}[case]
    before = _snapshot(repo)

    rc = _resolved_by(repo, "--reason", "Merged in infra", "--ref", ref, "--test", TEST_REF)

    out = capsys.readouterr().out
    assert rc == 1, out
    assert f"Unresolvable --ref: {ref}" in out
    assert _snapshot(repo) == before


def test_resolved_by_ref_from_the_ecosystem_missing_on_this_machine_refuses(
    repo: Path, eco_other: dict[str, object], capsys: pytest.CaptureFixture[str]
) -> None:
    before = _snapshot(repo)

    rc = _resolved_by(repo, "--reason", "Merged in infra", "--ref", f"gone:{eco_other['work']}", "--test", TEST_REF)

    out = capsys.readouterr().out
    assert rc == 1, out
    assert f"Registered repository gone is not at {Path(str(eco_other['gone'])).resolve()} on this machine." in out
    assert _snapshot(repo) == before


def test_resolved_by_test_does_not_resolve_through_the_ecosystem_registry(
    repo: Path, eco_other: dict[str, object], capsys: pytest.CaptureFixture[str]
) -> None:
    test = "infra:tests/test_infra.py"
    before = _snapshot(repo)

    rc = _resolved_by(repo, "--reason", "Merged in infra", "--ref", f"infra:{eco_other['work']}", "--test", test)

    out = capsys.readouterr().out
    assert rc == 1, out
    assert f"Unresolvable --test: {test}" in out
    assert _snapshot(repo) == before


def test_resolved_by_leaves_a_foreign_untracked_sldb_file_untracked(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ref = _work_commit(repo)
    foreign = repo / ".sldb" / "core" / "documents" / "foreign.yaml"
    foreign.parent.mkdir(parents=True, exist_ok=True)
    foreign.write_text("id: foreign\n", encoding="utf-8")

    rc = _resolved_by(repo, "--reason", "Merged", "--ref", ref, "--test", TEST_REF)

    assert rc == 0, capsys.readouterr().out
    rel = ".sldb/core/documents/foreign.yaml"
    assert _git(repo, "status", "--porcelain", "--untracked-files=all", "--", ".sldb") == f"?? {rel}"
    assert rel not in _git(repo, "show", "--name-only", "--format=", "HEAD")


# Other toolchains and task.docs/task.decision validation evidence --------------------


def test_resolved_by_closes_a_code_task_with_a_clojure_test_under_test(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(repo / "test" / "kimun" / "foo_test.cljc", "(ns kimun.foo-test)\n")

    rc = _resolved_by(
        repo,
        "--reason",
        "Merged through PR 42",
        "--ref",
        _work_commit(repo),
        "--test",
        "test/kimun/foo_test.cljc",
    )

    assert rc == 0, capsys.readouterr().out
    message = _git(repo, "log", "-1", "--format=%B")
    assert "Closeout-Test: test/kimun/foo_test.cljc" in message


def _docs_task_text() -> str:
    return (
        _task(["docs/guide.md"])
        .replace("task_type: task.code", "task_type: task.docs")
        .replace("- pytest\n", "- bb test test/kimun/foo_test.cljc\n")
    )


def test_resolved_by_closes_a_docs_task_citing_its_validation_command(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _make_repo(tmp_path / "repo", task_text=_docs_task_text())
    _write(root / "test" / "kimun" / "foo_test.cljc", "(ns kimun.foo-test)\n")

    rc = _resolved_by(
        root,
        "--reason",
        "Merged through PR 42",
        "--ref",
        _work_commit(root),
        "--validation",
        "bb test test/kimun/foo_test.cljc",
    )

    out = capsys.readouterr().out
    assert rc == 0, out
    message = _git(root, "log", "-1", "--format=%B")
    assert "Closeout-Validation: bb test test/kimun/foo_test.cljc" in message
    assert "Closeout-Test:" not in message
    assert not (root / "desk" / "tasks" / "task-x.md").exists()


def test_resolved_by_accepts_a_validation_command_cited_as_test_for_a_docs_task(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _make_repo(tmp_path / "repo", task_text=_docs_task_text())

    rc = _resolved_by(
        root,
        "--reason",
        "Merged through PR 42",
        "--ref",
        _work_commit(root),
        "--test",
        "bb test test/kimun/foo_test.cljc",
    )

    assert rc == 0, capsys.readouterr().out
    message = _git(root, "log", "-1", "--format=%B")
    assert "Closeout-Validation: bb test test/kimun/foo_test.cljc" in message


def test_resolved_by_refuses_a_validation_the_docs_task_does_not_declare(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _make_repo(tmp_path / "repo", task_text=_docs_task_text())
    before = _snapshot(root)

    rc = _resolved_by(
        root,
        "--reason",
        "Merged through PR 42",
        "--ref",
        _work_commit(root),
        "--validation",
        "bb test test/kimun/other_test.cljc",
    )

    out = capsys.readouterr().out
    assert rc == 1
    assert "Unresolvable --validation: bb test test/kimun/other_test.cljc" in out
    assert _snapshot(root) == before


def test_resolved_by_closes_an_aggregate_task_without_a_test(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """task.aggregate declares only [commit] as closeout evidence: no --test is required."""
    aggregate = _task([]).replace("task_type: task.code", "task_type: task.aggregate")
    root = _make_repo(tmp_path / "repo", task_text=aggregate)

    rc = _resolved_by(root, "--reason", "Children closed it", "--ref", _work_commit(root))

    out = capsys.readouterr().out
    assert rc == 0, out
    assert f"Closing commit {_git(root, 'rev-parse', 'HEAD')[:12]} made in resolved-by mode" in out
    message = _git(root, "log", "-1", "--format=%B")
    assert "Closeout-Mode: resolved-by" in message
    assert "Closeout-Test:" not in message
    assert not (root / "desk" / "tasks" / "task-x.md").exists()


def test_resolved_by_validation_alone_does_not_close_a_code_task(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before = _snapshot(repo)

    rc = _resolved_by(
        repo,
        "--reason",
        "Merged through PR 42",
        "--ref",
        _work_commit(repo),
        "--validation",
        "pytest",
    )

    out = capsys.readouterr().out
    assert rc == 1, out
    assert "at least one --test" in out
    assert _snapshot(repo) == before
