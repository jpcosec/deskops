"""``deskops closeout resolved-by --authorized-by``: close an integrated task with a human's permission.

JP, 2026-11-30: a task whose work is already integrated (PR merged in its owning repo) but
never went through its review cycle can be closed with a human's explicit permission, leaving
a comment, without fabricating review receipts. The normal gates stay as they are.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from deskops.core.closure import MANUAL_CLOSE_REVIEW, ClosureService
from deskops.operations import DeskopsOperations
from deskops.surfaces.cli.main import main
from tests.ops.test_closeout_resolved_by import (
    PR_URL,
    TEST_REF,
    _capture_task_before_close,
    _git,
    _make_repo,
    _resolved_by,
    _snapshot,
    _work_commit,
)

REASON = "integrada: PR #42; JP autoriza cerrarla sin el ciclo de revision"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return _make_repo(tmp_path / "repo")


def test_manual_close_with_permission_closes_without_a_test_and_leaves_the_trace(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = _capture_task_before_close(monkeypatch)
    ref = _work_commit(repo)

    rc = _resolved_by(repo, "--reason", REASON, "--ref", ref, "--ref", PR_URL, "--authorized-by", "JP")

    out = capsys.readouterr().out
    assert rc == 0, out
    assert "manually, authorized by JP (no review receipt)" in out
    assert REASON in out

    # The task records the closing state the lifecycle allows from any node.
    assert seen["route"] == "resolved-by"
    # The task document is rewritten by the close itself (deskops E1); before it, it is still active.
    assert "status: active" in seen["task"]

    # The closing commit says it was manual, who authorized it, why, and the integration evidence.
    message = _git(repo, "log", "-1", "--format=%B")
    assert "Closeout-Mode: resolved-by" in message
    assert f"Closeout-Reason: {REASON}" in message
    assert f"Closeout-Ref: {ref}" in message
    assert f"Closeout-Ref: {PR_URL}" in message
    assert "Closeout-Test:" not in message
    assert _git(repo, "log", "-1", "--format=%(trailers:key=Closeout-Authorized-By,valueonly)") == "JP"
    assert _git(repo, "log", "-1", "--format=%(trailers:key=Closeout-Review,valueonly)") == MANUAL_CLOSE_REVIEW
    assert MANUAL_CLOSE_REVIEW.startswith("none")

    entry = json.loads((repo / "runs" / "subagents" / "index.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert entry["mode"] == "resolved-by"
    assert entry["authorized_by"] == "JP"

    # No review receipt was written: nothing claims a review that never happened.
    changed = _git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert sorted(changed) == ["desk/tasks/Board.md", "desk/tasks/task-x.md", "runs/subagents/index.jsonl"]
    assert not (repo / "desk" / "reviews").exists()
    assert not (repo / "desk" / "tasks" / "task-x.md").exists()
    assert _git(repo, "status", "--porcelain") == ""


def test_manual_close_still_checks_a_test_it_is_given(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ref = _work_commit(repo)

    rc = _resolved_by(repo, "--reason", REASON, "--ref", ref, "--test", TEST_REF, "--authorized-by", "  JP   Perez ")

    assert rc == 0, capsys.readouterr().out
    message = _git(repo, "log", "-1", "--format=%B")
    assert f"Closeout-Test: {TEST_REF}" in message
    assert _git(repo, "log", "-1", "--format=%(trailers:key=Closeout-Authorized-By,valueonly)") == "JP Perez"


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        pytest.param(
            ["--reason", REASON, "--ref", "{commit}", "--authorized-by", "   "],
            "--authorized-by needs the name of the human",
            id="blank-permission",
        ),
        pytest.param(
            ["--reason", "  ", "--ref", "{commit}", "--authorized-by", "JP"],
            "Resolved-by needs a non-empty --reason",
            id="blank-reason",
        ),
        pytest.param(
            ["--reason", REASON, "--ref", PR_URL, "--authorized-by", "JP"],
            "at least one --ref naming a commit",
            id="permission-does-not-replace-the-integration-commit",
        ),
        pytest.param(
            ["--reason", REASON, "--ref", "{commit}", "--test", "tests/test_missing.py", "--authorized-by", "JP"],
            "Unresolvable --test: tests/test_missing.py",
            id="permission-does-not-excuse-a-bad-test",
        ),
    ],
)
def test_manual_close_without_permission_or_reason_refuses_and_writes_nothing(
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


def test_without_permission_a_test_is_still_required(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    commit = _work_commit(repo)
    before = _snapshot(repo)

    rc = _resolved_by(repo, "--reason", REASON, "--ref", commit)

    assert rc == 2
    assert "only with a human's explicit permission, --authorized-by <name>" in capsys.readouterr().err
    assert _snapshot(repo) == before


def test_manual_close_requires_the_reason_flag(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    before = _snapshot(repo)

    rc = _resolved_by(repo, "--ref", _work_commit(repo), "--authorized-by", "JP")

    assert rc == 2
    assert "--reason" in capsys.readouterr().err
    assert _snapshot(repo) == before


def test_service_refuses_a_blank_authorizer_and_writes_nothing(repo: Path) -> None:
    before = _snapshot(repo)

    outcome = ClosureService(repo, DeskopsOperations(repo)).close_resolved_by(
        "task-x", reason=REASON, refs=[_work_commit(repo)], tests=None, authorized_by=""
    )

    assert outcome.exit_code == 1
    assert any("--authorized-by needs the name of the human" in line for line in outcome.messages)
    assert _snapshot(repo) == before


def test_normal_closeout_without_receipts_still_blocks(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The permission lives only on resolved-by: ``closeout commit`` keeps its gate and has no such flag."""
    before = _snapshot(repo)

    rc = main(
        [
            "closeout",
            "commit",
            "--root",
            str(repo),
            "--task",
            "task-x",
            "--no-run",
            "--reason",
            REASON,
            "--paths",
            "desk/tasks/task-x.md",
        ]
    )

    assert rc == 1
    assert "Closeout gate blocked task-x" in capsys.readouterr().out
    assert (repo / "desk" / "tasks" / "task-x.md").exists()
    assert _snapshot(repo)[2] == before[2]

    rc = main(
        [
            "closeout",
            "commit",
            "--root",
            str(repo),
            "--task",
            "task-x",
            "--no-run",
            "--reason",
            REASON,
            "--authorized-by",
            "JP",
        ]
    )
    assert rc == 2
    assert "--authorized-by" in capsys.readouterr().err
    assert _snapshot(repo)[2] == before[2]
