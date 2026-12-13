from __future__ import annotations

from pathlib import Path

from deskops.core import doc_access
from deskops.surfaces.cli.main import main


def _board(root: Path) -> str:
    return (root / "desk" / "tasks" / "Board.md").read_text(encoding="utf-8")


def test_edit_task_does_not_rewrite_board_and_task_routes_by_computation(tmp_path: Path, capsys) -> None:
    """The Board is a computed view: neither `add task` nor `edit task` rewrites Board.md, and the
    task routes because its TaskDoc exists under desk/tasks/ (docs/board-writers.md)."""
    assert main(["init", str(tmp_path)]) == 0
    board_before = _board(tmp_path)
    assert (
        main(
            [
                "add",
                "task",
                "--root",
                str(tmp_path),
                "--title",
                "Prueba board",
                "--task-type",
                "task.code",
                "--goal",
                "objetivo viejo",
                "--why",
                "w",
                "--scope",
                "s",
                "--implementation-path",
                "i",
                "--done-when",
                "d",
                "--validation",
                "pytest",
            ]
        )
        == 0
    )
    assert _board(tmp_path) == board_before
    assert doc_access.board_task_refs(tmp_path) == ["desk/tasks/task-prueba-board.md"]

    assert main(["edit", "task", "task-prueba-board", "goal", "objetivo nuevo", "--root", str(tmp_path)]) == 0
    assert _board(tmp_path) == board_before

    assert main(["edit", "task", "task-prueba-board", "title", "Titulo nuevo", "--root", str(tmp_path)]) == 0
    assert _board(tmp_path) == board_before

    payload = doc_access.read_doc(tmp_path / "desk/tasks/task-prueba-board.md", doc_access.TaskDoc)
    assert payload["goal"] == "objetivo nuevo"
    assert payload["title"] == "Titulo nuevo"
