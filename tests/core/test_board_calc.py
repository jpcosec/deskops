"""El Board es una vista calculada: ningún verbo de tareas reescribe Board.md.

Escenario de dos sesiones: cada una crea una tarea distinta con su propia
instancia de operaciones y el Board no cambia en ninguna de las dos, así que
no hay conflicto posible en ese archivo. La fase de una tarea es su campo
`phase` (se edita con `deskops edit task`); declarar una fase en el Board no
escribe las tareas que la forman.
"""

from __future__ import annotations

import json
from pathlib import Path

from deskops.core import doc_access
from deskops.operations import DeskopsOperations
from deskops.surfaces.cli.commands.view import board_view
from deskops.surfaces.cli.main import main


def _create(root: Path, title: str) -> str:
    ops = DeskopsOperations(root)
    return ops.create_task_bundle(
        {
            "title": title,
            "goal": "goal",
            "scope": "s",
            "implementation_path": "i",
            "done_when": "d",
            "validation": ["pytest -q"],
            "task_type": "task.code",
        }
    ).task_id


def test_dos_sesiones_crean_tareas_distintas_sin_tocar_el_board(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    board = root / "desk" / "tasks" / "Board.md"
    before = board.read_bytes()

    primera = _create(root, "Sesion uno")
    assert board.read_bytes() == before
    segunda = _create(root, "Sesion dos")
    assert board.read_bytes() == before

    refs = doc_access.board_task_refs(root)
    assert set(refs) == {f"desk/tasks/{primera}.md", f"desk/tasks/{segunda}.md"}
    assert refs == sorted(refs)  # sin lista legada, el orden calculado es por path

    view = board_view(root)
    ids = {card["id"] for column in view["columns"] for card in column["tasks"]}
    assert {primera, segunda} <= ids


def test_la_fase_es_un_campo_de_la_tarea_editable_sin_tocar_el_board(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    board = root / "desk" / "tasks" / "Board.md"
    task_id = _create(root, "Tarea de fase")
    assert main(["edit", "board", "Board", "phases", json.dumps([{"id": "fase-1"}]), "--root", str(root)]) == 0
    after_phase_decl = board.read_bytes()

    assert main(["edit", "task", task_id, "phase", "fase-1", "--root", str(root)]) == 0
    assert board.read_bytes() == after_phase_decl

    task = doc_access.read_doc(root / "desk/tasks" / f"{task_id}.md", doc_access.TaskDoc)
    assert task["phase"] == "fase-1"

    view = board_view(root)
    [fase] = view["phases"]
    assert fase["id"] == "fase-1"
    assert [t["id"] for t in fase["tasks"]] == [task_id]


def test_view_board_json_conserva_la_forma_del_contrato(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    _create(root, "Forma del contrato")
    view = board_view(root)
    assert set(view) == {"view", "contract", "root", "board", "columns", "phases", "counts", "errors"}
    assert set(view["board"]) == {"path", "pills"}
    assert set(view["counts"]) == {"tasks", "by_node", "gates_holding", "gates_total"}
    assert view["counts"]["tasks"] == 1
    assert isinstance(view["columns"], list) and isinstance(view["phases"], list)
