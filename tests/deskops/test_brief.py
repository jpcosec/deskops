"""deskops brief arma el encargo de un ejecutor desde la tarea, sin escribir nada."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from deskops import create, init_desk
from deskops.operations import interface

TASK = {
    "id": "task-pantalla",
    "title": "Pantalla de configuración",
    "goal": "La pantalla monta sus vistas.",
    "scope": "Solo esta pantalla.",
    "implementation_path": "Componentes y su test.",
    "done_when": "Sus vistas montan.",
    "task_type": "task.docs",
    "validation": ["npm run build", "npx vitest run src/pantalla"],
}


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    create(root, "TaskDocsDoc", TASK)
    return root


def _status(root: Path) -> str:
    return subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True).stdout


def test_brief_carries_the_task_and_only_its_validation_and_writes_nothing(desk: Path) -> None:
    before = _status(desk)
    text = interface.brief("task-pantalla", root=str(desk))
    assert _status(desk) == before
    assert "La pantalla monta sus vistas." in text
    section = text.split("## Validación", 1)[1]
    commands = [line for line in section.splitlines() if line.startswith("- `")]
    assert commands == ["- `npm run build`", "- `npx vitest run src/pantalla`"]
    assert "run_dir: -" not in text
