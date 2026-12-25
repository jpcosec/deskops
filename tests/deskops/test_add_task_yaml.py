"""add task from a YAML or JSON source: pills are bound, unknown fields are refused."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml

from deskops import create, init_desk
from deskops.operations import interface
from deskops.operations.interface import OperationError

WORK = {
    "id": "task-obra",
    "title": "obra",
    "goal": "g",
    "scope": "s",
    "implementation_path": "i",
    "done_when": "d",
    "task_type": "task.docs",
    "validation": ["true"],
}
PILL = {"title": "Una guía", "what": "w", "why": "y", "when": "n", "where": "r", "how": "h", "how_not": "x"}


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    create(root, "TaskDocsDoc", WORK)
    return str(root)


def _pill(desk: str) -> str:
    return interface.add_pill(root=desk, work="task-obra", exit="atom", **PILL)["id"]


def _yaml(desk: str, data: dict) -> str:
    path = Path(desk) / "task.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return str(path)


def _fields(**extra: object) -> dict:
    return {"title": "Una tarea", "goal": "g", "scope": "s", "task_type": "task.docs", "validation": ["true"], **extra}


def test_pills_in_the_yaml_are_bound(desk: str) -> None:
    pill = _pill(desk)
    created = interface.add_task(root=desk, from_yaml=_yaml(desk, _fields(pills=[pill])))
    task = interface.show_task(created["id"], root=desk)
    assert task["pills"] == [pill]


def test_a_pill_that_does_not_exist_fails(desk: str) -> None:
    with pytest.raises(OperationError):
        interface.add_task(root=desk, from_yaml=_yaml(desk, _fields(pills=["pill-que-no-existe"])))


def test_an_unknown_field_is_named_not_dropped(desk: str) -> None:
    with pytest.raises(OperationError, match="Task fields not known: colour, priority"):
        interface.add_task(root=desk, from_yaml=_yaml(desk, _fields(priority="alta", colour="rojo")))
