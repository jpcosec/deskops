"""Comments on a task: add (quoted and whole-task), list, resolve, through the operations interface."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from deskops import create, init_desk
from deskops.operations import interface

TASK = {
    "id": "task-comentable",
    "title": "Comentable",
    "goal": "Una tarea sobre la que se comenta.",
    "scope": "Solo el núcleo de deskops.",
    "implementation_path": "create() sobre sldb.api en una transacción.",
    "done_when": "La tarea nace en ritual-execution con status draft.",
    "task_type": "task.docs",
    "validation": ["pytest -q tests/deskops"],
}


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    create(root, "TaskDocsDoc", TASK)
    return str(root)


def test_add_list_resolve(desk: str) -> None:
    quoted = interface.comment_add(
        "task-comentable",
        "Falta decir cuál es el núcleo.",
        quote="el núcleo de deskops",
        field="scope",
        author="ana",
        root=desk,
    )
    whole = interface.comment_add("task-comentable", "Se ve bien.", author="beto", root=desk)
    assert quoted["id"] == "comment-task-comentable-1" and whole["id"] == "comment-task-comentable-2"
    assert quoted["status"] == "open" and quoted["quote"] == "el núcleo de deskops" and quoted["field"] == "scope"
    assert whole["quote"] == "" and whole["field"] == ""
    assert (Path(desk) / "desk" / "comments" / "comment-task-comentable-1.md").is_file()

    listed = interface.comment_list(task="task-comentable", root=desk)
    assert [c["author"] for c in listed["comments"]] == ["ana", "beto"]
    assert listed["open"] == 2

    done = interface.comment_resolve(quoted["id"], by="beto", version=quoted["revision"], root=desk)
    assert done["status"] == "resolved" and done["resolved_by"] == "beto" and done["resolved_at"]
    assert interface.comment_list(status="open", root=desk)["count"] == 1
    assert interface.comment_list(status="resolved", root=desk)["comments"][0]["id"] == quoted["id"]

    with pytest.raises(interface.OperationError, match="already resolved"):
        interface.comment_resolve(quoted["id"], root=desk)
    with pytest.raises(interface.StaleVersion):
        interface.comment_resolve(whole["id"], version="0" * 64, root=desk)


def test_refusals(desk: str) -> None:
    with pytest.raises(interface.OperationError, match="empty"):
        interface.comment_add("task-comentable", "  ", root=desk)
    with pytest.raises(Exception, match="no document"):
        interface.comment_add("task-no-existe", "hola", root=desk)
