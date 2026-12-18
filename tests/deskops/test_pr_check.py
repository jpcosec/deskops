"""deskops pr check: the PR's document exists, validates and names real work."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from deskops.operations import interface
from deskops.operations.interface import OperationError


def _git(root: Path, *argv: str) -> None:
    subprocess.run(["git", "-C", str(root), *argv], check=True, capture_output=True)


def _doc(origin: str = "task-viva", testing: str = "pytest en verde") -> str:
    return f"""---
id: pr-7
pr: 7
branch: rama
origin:
- {origin}
ci_commit: ''
ci_seconds: 0
ci_tests: 0
---

# Un cambio

## Qué cambia y por qué

Algo.

## Cómo se probó

{testing}

## Qué queda pendiente

Nada.
"""


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "desk" / "tasks").mkdir(parents=True)
    (root / "desk" / "PRS").mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.invalid")
    _git(root, "config", "user.name", "t")
    (root / "desk" / "tasks" / "task-viva.md").write_text("x\n")
    (root / "desk" / "tasks" / "task-cerrada.md").write_text("x\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "tareas")
    _git(root, "rm", "-q", "desk/tasks/task-cerrada.md")
    _git(root, "commit", "-q", "-m", "closeout")
    return root


def _write(root: Path, text: str) -> None:
    (root / "desk" / "PRS" / "pr-7.md").write_text(text)


def test_a_complete_document_passes_even_for_a_task_closed_in_git(repo: Path) -> None:
    _write(repo, _doc())
    assert interface.pr_check(7, root=str(repo))["ok"] is True
    _write(repo, _doc(origin="task-cerrada"))
    assert interface.pr_check(7, root=str(repo))["ok"] is True
    _write(repo, _doc(origin="nota libre sin tarea"))
    assert interface.pr_check(7, root=str(repo))["ok"] is True


def test_a_missing_document_fails(repo: Path) -> None:
    with pytest.raises(OperationError, match="pr-7.md"):
        interface.pr_check(7, root=str(repo))


def test_a_blank_field_fails(repo: Path) -> None:
    _write(repo, _doc(testing="   "))
    with pytest.raises(OperationError, match="testing"):
        interface.pr_check(7, root=str(repo))


def test_a_task_that_never_existed_fails(repo: Path) -> None:
    _write(repo, _doc(origin="task-inventada"))
    with pytest.raises(OperationError, match="task-inventada"):
        interface.pr_check(7, root=str(repo))
