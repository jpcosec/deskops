"""list tasks muestra el host de cada tarea (tag host:<valor>) y filtra por host, también sin host."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from deskops import create, init_desk
from deskops.operations import interface


def _task(task_id: str, tags: list[str]) -> dict:
    return {
        "id": task_id,
        "title": task_id,
        "goal": "Una tarea.",
        "scope": "Solo el test.",
        "implementation_path": "Ninguno.",
        "done_when": "Nunca.",
        "task_type": "task.docs",
        "validation": ["true"],
        "tags": tags,
    }


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    create(root, "TaskDocsDoc", _task("task-en-robocop", ["host:robocop2"]))
    create(root, "TaskDocsDoc", _task("task-en-local", ["host:local"]))
    create(root, "TaskDocsDoc", _task("task-sin-host", []))
    return str(root)


def test_every_task_carries_its_host(desk: str) -> None:
    hosts = {card["id"]: card["host"] for card in interface.list_tasks(root=desk)}
    assert hosts == {"task-en-robocop": "robocop2", "task-en-local": "local", "task-sin-host": None}


def test_host_filters_by_value_and_none_means_without_host(desk: str) -> None:
    assert [c["id"] for c in interface.list_tasks(root=desk, host="robocop2")] == ["task-en-robocop"]
    assert [c["id"] for c in interface.list_tasks(root=desk, host="none")] == ["task-sin-host"]
