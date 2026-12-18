"""Al crear una tarea desde un ítem del cajón, el ítem se borra y la tarea guarda su puntero a git."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from deskops import init_desk
from deskops.operations import interface
from deskops.operations.interface import OperationError

FIELDS = {
    "goal": "g",
    "scope": "s",
    "implementation_path": "i",
    "done_when": "d",
    "task_type": "task.docs",
    "validation": ["true"],
}


def _git(root: Path, *argv: str) -> str:
    return subprocess.run(["git", *argv], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@t")
    _git(root, "config", "user.name", "t")
    init_desk(root)
    return root


def _item(root: Path, rel: str, text: str, *, commit: bool = True) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    if commit:
        _git(root, "add", rel)
        _git(root, "commit", "-q", "-m", "item")


def test_the_item_is_deleted_and_the_task_reads_it_from_git(desk: Path) -> None:
    rel = "desk/drawer/tasks/task-x.md"
    _item(desk, rel, "# Ítem x\n\nTexto original.\n")
    sha = _git(desk, "log", "-1", "--format=%H", "--", rel)
    interface.add_task(title="Tarea x", from_drawer=rel, root=str(desk), **FIELDS)
    task = interface.show_task("task-tarea-x", root=str(desk))
    assert task["from_drawer"] == f"{rel}@{sha}"
    assert not (desk / rel).exists()
    found = interface.origin("task-tarea-x", root=str(desk))
    assert found["path"] == rel and found["commit"] == sha
    assert "Texto original." in found["text"]


def test_an_uncommitted_item_is_refused(desk: Path) -> None:
    rel = "desk/drawer/tasks/task-y.md"
    _item(desk, rel, "# Ítem y\n", commit=False)
    with pytest.raises(OperationError):
        interface.add_task(title="Tarea y", from_drawer=rel, root=str(desk), **FIELDS)
    assert (desk / rel).exists()


def test_a_plan_is_kept(desk: Path) -> None:
    rel = "desk/drawer/plans/p/README.md"
    _item(desk, rel, "# Plan p\n")
    interface.add_task(title="Tarea p", from_drawer=rel, root=str(desk), **FIELDS)
    assert (desk / rel).exists()
    assert interface.show_task("task-tarea-p", root=str(desk))["from_drawer"].startswith(f"{rel}@")


def test_the_deleted_item_leaves_the_store_too(desk: Path) -> None:
    from sldb.api import indexed_documents

    from deskops import create

    rel = "desk/drawer/tasks/task-w.md"
    create(
        desk,
        "TaskDoc",
        {"id": "task-w", "title": "w", "goal": "g", "scope": "s", "implementation_path": "i", "done_when": "d"},
        path=rel,
        name="drawer-task-w",
    )
    _git(desk, "add", "-A")
    _git(desk, "commit", "-q", "-m", "drawer")
    interface.add_task(title="Tarea w", from_drawer=rel, root=str(desk), **FIELDS)
    assert not (desk / rel).exists()
    assert rel not in {row["path"] for row in indexed_documents(desk / ".sldb")}
