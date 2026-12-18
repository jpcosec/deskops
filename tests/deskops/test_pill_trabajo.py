"""Una pill declara el trabajo al que pertenece y cómo termina."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from deskops import create, init_desk
from deskops.operations import interface
from deskops.operations.closeout import _pill_notices
from deskops.operations.interface import OperationError
from deskops.operations.mantenimiento import _pill_work_check

TASK = {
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
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    create(root, "TaskDocsDoc", TASK)
    return root


def test_a_pill_needs_existing_work_and_an_exit(desk: Path) -> None:
    with pytest.raises(OperationError):
        interface.add_pill(root=str(desk), exit="atom", **PILL)
    with pytest.raises(OperationError):
        interface.add_pill(root=str(desk), work="task-no-existe", exit="atom", **PILL)
    with pytest.raises(OperationError):
        interface.add_pill(root=str(desk), work="task-obra", exit="otra", **PILL)
    interface.add_pill(root=str(desk), work="task-obra", exit="atom", **PILL)


def test_closing_the_work_notices_its_pills_and_doctor_finds_orphans(desk: Path) -> None:
    interface.add_pill(root=str(desk), work="task-obra", exit="atom", **PILL)
    assert _pill_notices(desk, "task-obra") == ["pill-una-guia: exit=atom"]
    assert _pill_work_check(desk)[1] == []

    from sldb.api import transaction

    from deskops.documents import _store

    with transaction(_store(str(desk))) as tx:
        tx.delete("desk/tasks/task-obra.md")
    assert any("pill-una-guia" in alert and "orphan" in alert for alert in _pill_work_check(desk)[1])


def test_an_old_pill_without_work_is_still_read_and_counted(desk: Path) -> None:
    payload = {**PILL, "id": "pill-vieja", "title": "vieja", "status": "active", "tags": [], "pointers": []}
    create(desk, "PillDoc", payload)
    assert "1 pills sin work" in _pill_work_check(desk)[1]


def test_a_pill_retires_with_its_reason_unless_a_task_binds_it(desk: Path) -> None:
    import json

    interface.add_pill(root=str(desk), work="task-obra", exit="atom", **PILL)
    interface.bind_pill("task-obra", "pill-una-guia", root=str(desk))
    with pytest.raises(OperationError, match="task-obra"):
        interface.pill_retire("pill-una-guia", reason="graduada", root=str(desk))
    interface.edit_document("task", "task-obra", "pills", "[]", root=str(desk))
    interface.pill_retire("pill-una-guia", reason="graduada a átomo", ref=["atom-x"], root=str(desk))
    assert not (desk / "desk" / "contexts" / "pill-una-guia.md").exists()
    last = json.loads((desk / "desk" / "retirements.jsonl").read_text().splitlines()[-1])
    assert last == {"path": "desk/contexts/pill-una-guia.md", "reason": "graduada a átomo", "refs": ["atom-x"]}
