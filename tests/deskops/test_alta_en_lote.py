"""add tasks crea varias tareas desde un YAML en una sola transacción."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml

from deskops import init_desk
from deskops.operations import interface
from deskops.operations.interface import OperationError


def _child(name: str) -> dict:
    return {
        "id": f"task-{name}",
        "title": name,
        "goal": "g",
        "scope": "s",
        "implementation_path": "i",
        "done_when": f"{name} hecha",
        "task_type": "task.docs",
        "validation": ["true"],
    }


AGGREGATE = {
    "id": "task-macro",
    "title": "macro",
    "goal": "g",
    "scope": "s",
    "implementation_path": "i",
    "done_when": "todo junto",
    "task_type": "task.aggregate",
    "validation": ["true"],
    "depends_on": ["task-a", "task-b", "task-c"],
}


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    return root


def _ids(root: Path) -> set[str]:
    return {row["id"] for row in interface.list_tasks(root=str(root))}


def test_an_aggregate_and_three_children_are_created_together(desk: Path) -> None:
    source = desk / "lote.yml"
    source.write_text(yaml.safe_dump([AGGREGATE, _child("a"), _child("b"), _child("c")]))
    created = interface.add_tasks(str(source), root=str(desk))
    assert len(created) == 4
    assert {"task-macro", "task-a", "task-b", "task-c"} <= _ids(desk)


def test_one_bad_task_leaves_none(desk: Path) -> None:
    bad = _child("c")
    bad["task_type"] = "task.no-existe"
    source = desk / "lote.yml"
    source.write_text(yaml.safe_dump([AGGREGATE, _child("a"), _child("b"), bad]))
    with pytest.raises(OperationError, match="task-c"):
        interface.add_tasks(str(source), root=str(desk))
    assert not {"task-macro", "task-a", "task-b", "task-c"} & _ids(desk)
    assert not list((desk / "desk" / "tasks").glob("task-[abc].md"))
