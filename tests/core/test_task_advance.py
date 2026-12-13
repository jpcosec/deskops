"""Ejemplo de la capa core: una tarea avanza por sus aristas y no salta al cierre.

Sin subprocesos (ban autouse de ``tests/core/conftest.py``): todo corre en
proceso contra la fixture ``desk`` de ``tests/conftest.py``. Convención en
``tests/README.md``.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from activation_receipts import accept_receipts  # noqa: E402

from deskops.core import doc_access, lifecycle  # noqa: E402
from deskops.core.models.task import TaskDoc  # noqa: E402
from deskops.operations import DeskopsOperations  # noqa: E402


def _current_node(root: Path, task_id: str) -> str:
    task_path = root / "desk" / "tasks" / f"{task_id}.md"
    payload = doc_access.read_doc(task_path, TaskDoc)
    return str(payload.get("current_node") or "")


def test_una_tarea_avanza_por_sus_aristas_y_la_regla_rechaza_el_salto_a_cierre(desk) -> None:
    root, task_id = desk.root, desk.task_id
    operations = DeskopsOperations(root)
    task_path = root / "desk" / "tasks" / f"{task_id}.md"
    document = lifecycle.task_document(root, task_path)
    assert document is not None

    # La regla rechaza el salto directo a cierre: `task_completes` no sale del
    # nodo de entrada, así que no se toma y el archivo no cambia.
    start_node = _current_node(root, task_id)
    before = task_path.read_bytes()
    rejected = lifecycle.take(
        root, document, start_node, "active", relation="task_completes", dry_run=True
    )
    assert not rejected.progressed
    assert "task_completes" in rejected.message and start_node in rejected.message
    assert task_path.read_bytes() == before

    # La regla de activación de `task.code` pide los recibos preflight/bundle
    # aceptados e intactos antes de salir de ejecución.
    accept_receipts(root, task_id)

    # Avanza por sus aristas declaradas: ejecución -> testing -> closeout.
    _, first = operations.advance_task(task_id)
    assert first is not None and first.progressed, first.message if first else None
    assert _current_node(root, task_id) == "ritual-testing"

    _, second = operations.advance_task(task_id)
    assert second is not None and second.progressed, second.message if second else None
    assert _current_node(root, task_id) == "ritual-closeout"

    # Desde la compuerta de cierre, `advance` no progresa: la regla de
    # cierre de `task.code` lo frena (sin la evidencia aceptada no hay cierre).
    _, third = operations.advance_task(task_id)
    assert third is not None and not third.progressed and third.blocked
    assert "ritual-closeout" in third.message
    assert _current_node(root, task_id) == "ritual-closeout"
