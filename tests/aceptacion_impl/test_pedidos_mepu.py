"""Tres arreglos de la CLI que pidió MEPU (16-12): nota vacía, sugerencia de cierre, promote con madre.

Especificación: desk/drawer/plans/pedidos-de-mepu-16-12 (puntos 4, 5 y 6).
"""

from __future__ import annotations

import pytest
from conftest import IMPL, Desk

pytestmark = pytest.mark.skipif(IMPL != "nuevo", reason="arreglos solo en deskops2; el paquete viejo sale en R8")


def test_nota_vacia_se_rechaza(desk: Desk) -> None:
    result = desk.run("message", "send", "   \n\t", "--title", "Vacia", expect=None)

    assert result.returncode != 0
    assert "vacío" in result.stdout + result.stderr
    assert not list((desk.root / "desk" / "inbox").glob("*vacia*.md"))


def test_closeout_en_draft_sugiere_resolved_by(desk: Desk) -> None:
    task_id = desk.add_task("Hecha a mano", task_type="task.docs")

    result = desk.run("closeout", "commit", "--task", task_id, "--no-run", "--reason", "r", expect=None)

    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert f"closeout resolved-by --task {task_id}" in output
    assert f"closeout supersede --task {task_id}" in output


def test_promote_con_inherits_from(desk: Desk) -> None:
    parent = desk.add_task("Madre")
    desk.run("message", "send", "Cuerpo de la hija.", "--title", "Hija")
    note = next((desk.root / "desk" / "inbox").glob("*hija.md"))

    desk.run("promote", "inbox-to-drawer-task", note.stem, "--inherits-from", parent)

    child = next((desk.root / "desk" / "drawer" / "tasks").glob("*hija*.md")).read_text(encoding="utf-8")
    assert "inherits_from" in child and parent in child
    assert not note.exists()


def test_promote_con_madre_inexistente_falla(desk: Desk) -> None:
    desk.run("message", "send", "Cuerpo.", "--title", "Huerfana")
    note = next((desk.root / "desk" / "inbox").glob("*huerfana.md"))

    result = desk.run("promote", "inbox-to-drawer-task", note.stem, "--inherits-from", "task-no-existe", expect=None)

    assert result.returncode != 0
    assert note.exists()
