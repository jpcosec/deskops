"""doctor avisa cuando una tarea hija repite el criterio de su aggregate."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from deskops import create, init_desk
from deskops.operations import interface  # noqa: F401  loads the operations in order
from deskops.operations.mantenimiento import _inherited_criteria_check

BASE = {"title": "t", "goal": "g", "scope": "s", "implementation_path": "i"}


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    create(
        root,
        "TaskAggregateDoc",
        {
            **BASE,
            "id": "task-macro",
            "task_type": "task.aggregate",
            "done_when": "La macro pasa F2",
            "validation": ["npm run e2e"],
        },
    )
    create(
        root,
        "TaskDocsDoc",
        {
            **BASE,
            "id": "task-micro-copia",
            "task_type": "task.docs",
            "inherits_from": ["task-macro"],
            "done_when": "Su pantalla compila",
            "validation": ["npm run e2e"],
        },
    )
    create(
        root,
        "TaskDocsDoc",
        {
            **BASE,
            "id": "task-micro-propia",
            "task_type": "task.docs",
            "inherits_from": ["task-macro"],
            "done_when": "Su pantalla compila",
            "validation": ["npm test -- pantalla"],
        },
    )
    return root


def test_doctor_alerts_on_a_child_that_copies_its_aggregate_criterion(desk: Path) -> None:
    errors, alerts, _ = _inherited_criteria_check(desk)
    assert errors == []
    text = "\n".join(alerts)
    assert "task-micro-copia" in text and "task-macro" in text and "npm run e2e" in text
    assert "task-micro-propia" not in text


def test_children_listed_in_the_aggregates_depends_on_count_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    micro = {**BASE, "task_type": "task.docs", "done_when": "Su pantalla compila"}
    create(root, "TaskDocsDoc", {**micro, "id": "task-pantalla", "validation": ["npm run e2e"]})
    create(
        root,
        "TaskAggregateDoc",
        {
            **BASE,
            "id": "task-f2",
            "task_type": "task.aggregate",
            "done_when": "El panel pasa",
            "validation": ["npm run e2e"],
            "depends_on": ["task-pantalla"],
        },
    )
    text = "\n".join(_inherited_criteria_check(root)[1])
    assert "task-pantalla" in text and "task-f2" in text
