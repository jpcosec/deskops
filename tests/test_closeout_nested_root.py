"""Closeout treats a subdirectory desk root as a prefix inside its Git repository."""

from __future__ import annotations

import json
from pathlib import Path

from test_closeout import _git, _make_repo, _write_board, _write_lifecycle_task

from deskops.surfaces.cli.main import main


def test_supersede_closes_tracked_task_from_nested_repo_root(tmp_path: Path, capsys) -> None:
    git_root = _make_repo(tmp_path)
    project_root = git_root / "packages" / "project"
    _write_lifecycle_task(project_root)
    _write_board(project_root)
    _git(git_root, "add", "packages/project/desk/tasks")
    _git(git_root, "commit", "-q", "-m", "route nested task")
    before = _git(git_root, "rev-parse", "HEAD")

    result = main(
        [
            "closeout",
            "supersede",
            "--root",
            str(project_root),
            "--task",
            "task-x",
            "--reason",
            "The nested task subject was removed",
            "--ref",
            before,
        ]
    )

    output = capsys.readouterr().out
    assert result == 0, output
    assert _git(git_root, "rev-list", "--count", f"{before}..HEAD") == "1"
    assert not (project_root / "desk/tasks/task-x.md").exists()
    board = (project_root / "desk/tasks/Board.md").read_text(encoding="utf-8")
    assert "task-x.md" not in board
    assert _git(git_root, "status", "--porcelain") == ""
    message = _git(git_root, "log", "-1", "--format=%B")
    assert "Closeout-Mode: superseded" in message
    assert "Closeout-Reason: The nested task subject was removed" in message
    assert "packages/project/desk/tasks/task-x.md" in _git(
        git_root, "show", "--format=", "--name-only", "HEAD"
    )
    entries = (project_root / "runs/subagents/index.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(entries[-1])["task_id"] == "task-x"
