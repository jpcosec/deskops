"""deskops reconcile: an open task whose Task-Id is on an integrated commit is pending closeout."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from deskops import create, init_desk
from deskops.operations import interface
from deskops.operations.reconcilio import _reconcile_check


def _task(task_id: str) -> dict:
    return {
        "id": task_id,
        "title": task_id,
        "goal": "g",
        "scope": "s",
        "implementation_path": "i",
        "done_when": "d",
        "task_type": "task.docs",
        "validation": ["true"],
    }


def _git(root: Path, *argv: str) -> None:
    subprocess.run(["git", "-C", str(root), *argv], check=True, capture_output=True)


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.invalid")
    _git(root, "config", "user.name", "t")
    init_desk(root)
    create(root, "TaskDocsDoc", _task("task-hecha"))
    create(root, "TaskDocsDoc", _task("task-pendiente"))
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "desk")
    (root / "codigo.txt").write_text("x\n")
    _git(root, "add", "codigo.txt")
    _git(root, "commit", "-q", "-m", "feat: lo de la tarea\n\nTask-Id: task-hecha")
    return root


def test_reconcile_lists_only_the_task_whose_commit_is_integrated(desk: Path) -> None:
    result = interface.reconcile(root=str(desk))
    assert result["branch"] == "HEAD"
    assert [item["task"] for item in result["integrated"]] == ["task-hecha"]
    assert result["integrated"][0]["subject"] == "feat: lo de la tarea"


def test_doctor_alerts_the_integrated_task(desk: Path) -> None:
    errors, alerts, _ = _reconcile_check(desk)
    assert errors == []
    assert alerts == ["1 tareas integradas sin cerrar: task-hecha"]
