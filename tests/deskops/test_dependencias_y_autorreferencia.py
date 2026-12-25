"""N7: una dependencia mal escrita se rechaza al escribirla. N11: la tarea no es evidencia de sí misma."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from deskops import create, init_desk
from deskops.operations import interface  # noqa: F401  loads the operations in order
from deskops.operations.flow import add_task, edit_document
from deskops.operations.interface import OperationError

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
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    create(root, "TaskDocsDoc", {**BASE, "id": "task-base"})
    return str(root)


def test_add_task_refuses_a_dependency_that_does_not_exist(desk: str) -> None:
    with pytest.raises(OperationError, match="task-no-existe"):
        add_task(
            root=desk,
            title="Depende de un fantasma",
            goal="g",
            scope="s",
            task_type="task.docs",
            validation=["true"],
            depends_on=["task-no-existe"],
        )
    made = add_task(
        root=desk,
        title="Depende de la base",
        goal="g",
        scope="s",
        task_type="task.docs",
        validation=["true"],
        depends_on=["task-base"],
    )
    assert made["id"] == "task-depende-de-la-base"


def test_editing_depends_on_to_a_missing_task_is_refused(desk: str) -> None:
    with pytest.raises(OperationError, match="task-no-existe"):
        edit_document("task", "task-base", "depends_on", '["task-base", "task-no-existe"]', root=desk)


def test_a_task_is_not_document_evidence_of_itself(desk: str) -> None:
    edit_document(
        "task",
        "task-base",
        "references",
        '["desk/tasks/task-base.md", "desk/reviews/task-base/preflight-1.md"]',
        root=desk,
    )
    from deskops.documents import read
    from deskops.operations.closeout import _evidence_found

    payload = read(desk, "TaskDocsDoc:task-base")
    found = _evidence_found(Path(desk), payload, ["commit", "document"])
    assert not found.get("document")


def test_a_dependency_that_shares_its_id_with_a_pill_still_resolves(desk: str) -> None:
    create(
        Path(desk),
        "PillDoc",
        {
            "id": "task-base",
            "title": "p",
            "status": "active",
            "summary": "",
            "current_node": "",
            "history": [],
            "what": "w",
            "why": "w",
            "when": "w",
            "where": "w",
            "how": "w",
            "how_not": "w",
            "tags": [],
            "pointers": [],
        },
    )
    made = add_task(
        root=desk,
        title="Depende de la base con pill",
        goal="g",
        scope="s",
        task_type="task.docs",
        validation=["true"],
        depends_on=["task-base"],
    )
    assert made["id"] == "task-depende-de-la-base-con-pill"
