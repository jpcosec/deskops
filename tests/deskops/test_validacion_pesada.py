"""doctor avisa cuando una tarea hija de un aggregate trae comandos de prueba pesados."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from deskops import create, init_desk
from deskops.operations import interface  # noqa: F401  loads the operations in order
from deskops.operations.mantenimiento import _heavy_validation_check

BASE = {"title": "t", "goal": "g", "scope": "s", "implementation_path": "i", "done_when": "d"}


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    create(root, "TaskAggregateDoc", {**BASE, "id": "task-macro", "task_type": "task.aggregate", "validation": ["x"]})
    micro = {**BASE, "task_type": "task.docs", "inherits_from": ["task-macro"]}
    create(root, "TaskDocsDoc", {**micro, "id": "task-micro-navegador", "validation": ["npx playwright test"]})
    create(root, "TaskDocsDoc", {**micro, "id": "task-micro-liviana", "validation": ["npm test -- pantalla"]})
    return root


def test_default_patterns_flag_the_browser_run(desk: Path) -> None:
    _, alerts, _ = _heavy_validation_check(desk)
    text = "\n".join(alerts)
    assert "task-micro-navegador" in text and "npx playwright test" in text
    assert "task-micro-liviana" not in text


def test_patterns_come_from_desk_config(desk: Path) -> None:
    config = desk / "desk" / "config.json"
    current = json.loads(config.read_text()) if config.exists() else {}
    config.write_text(json.dumps({**current, "heavy_validation": ["pantalla"]}))
    text = "\n".join(_heavy_validation_check(desk)[1])
    assert "task-micro-liviana" in text and "task-micro-navegador" not in text
