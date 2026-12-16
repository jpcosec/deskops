"""`deskops edit` toca el campo que nombra: no siembra el desk ni crea archivos.

Especificación: operaciones.md (editar un campo validado; la inicialización solo crea lo que
falta y es cosa de `init`, no de cada escritura). Portado de
tests/acceptance/test_edit_one_field.py, reescrito como proceso.
"""

from __future__ import annotations

from conftest import Desk


def test_edit_does_not_seed_missing_lifecycle_files(desk: Desk) -> None:
    task_id = desk.add_task("Una", task_type="task.code")
    task_path = desk.root / "desk" / "tasks" / f"{task_id}.md"
    lifecycle = desk.root / "desk" / "lifecycle"
    victim = next(iter(sorted(lifecycle.glob("*.md"))))
    victim.unlink()
    before = {p.relative_to(desk.root).as_posix() for p in (desk.root / "desk").rglob("*") if p.is_file()}

    desk.run("edit", "task", task_id, "goal", "a different goal")

    after = {p.relative_to(desk.root).as_posix() for p in (desk.root / "desk").rglob("*") if p.is_file()}
    assert after == before
    assert not victim.exists()
    assert "a different goal" in task_path.read_text(encoding="utf-8")


def test_edit_task_cannot_change_lifecycle_fields(desk: Desk) -> None:
    """`edit task` no cambia los campos del ciclo de vida: solo los cambian avanzar y cerrar
    (modelo.md §1 Tarea, ciclo-de-vida.md §Consistencia)."""
    task_id = desk.add_task("Protegida", task_type="task.code")
    for field, value in (
        ("status", "closed"),
        ("current_node", "ritual-closeout"),
        ("history", '["task_hands_to_testing"]'),
        ("task_type", "task.docs"),
    ):
        result = desk.run("edit", "task", task_id, field, value, expect=None)
        assert result.returncode != 0, f"edit {field} debió fallar:\n{result.stdout}\n{result.stderr}"
    text = desk.text(f"desk/tasks/{task_id}.md")
    assert "status: draft" in text
    assert "current_node: ritual-execution" in text
