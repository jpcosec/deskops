"""Un cierre no borra una tarea de la que heredan otras tareas."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from deskops import create, init_desk
from deskops.operations import interface  # noqa: F401  loads the operations in order
from deskops.operations.closeout import _delete_for_close
from deskops.operations.flow import edit_document
from deskops.operations.interface import OperationError, _task_row

BASE = {
    "title": "t",
    "goal": "g",
    "scope": "s",
    "implementation_path": "i",
    "done_when": "d",
    "task_type": "task.docs",
    "validation": ["true"],
}


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    create(root, "TaskDocsDoc", {**BASE, "id": "task-madre"})
    create(root, "TaskDocsDoc", {**BASE, "id": "task-hija", "inherits_from": ["task-madre"]})
    return root


def test_a_task_with_heirs_is_not_deleted(desk: Path) -> None:
    row = _task_row(str(desk), "task-madre")
    with pytest.raises(OperationError, match="task-hija"):
        _delete_for_close(desk, row)
    assert (desk / row["path"]).exists()

    edit_document("task", "task-hija", "inherits_from", "[]", root=str(desk))
    _delete_for_close(desk, _task_row(str(desk), "task-madre"))
    assert not (desk / row["path"]).exists()
