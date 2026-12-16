"""Un tag de un espacio de nombres no declarado se rechaza al escribir, nombrando el arreglo.

Especificación: modelo.md (convenciones: «Un espacio de nombres no declarado se rechaza al
escribir, y el error dice cómo declararlo») y operaciones.md (crear/editar falla si un tag usa
un espacio de nombres no declarado). Portado de tests/surfaces/test_tag_namespace_hint.py,
reescrito como proceso.
"""

from __future__ import annotations

from conftest import Desk


def test_undeclared_tag_namespace_is_refused_naming_add_namespace(desk: Desk) -> None:
    task_id = desk.add_task("Ruta", task_type="task.code")

    result = desk.run("edit", "task", task_id, "tags", '["ruta-critica:1"]', expect=None)
    assert result.returncode == 1
    assert "rules/builtin:tag_namespace:ruta-critica" in result.stderr
    assert "deskops atoms add-namespace ruta-critica" in result.stderr

    # El tag rechazado dejó la tarea editable.
    desk.run("edit", "task", task_id, "goal", "g2")

    desk.run(
        "atoms",
        "add-namespace",
        "ruta-critica",
        "--meaning",
        "Prioridad",
        "--use-when",
        "Bloquea el hito",
        "--do-not-use-when",
        "Prioridad general",
    )
    desk.run("edit", "task", task_id, "tags", '["ruta-critica:1"]')
    assert "ruta-critica:1" in desk.text(f"desk/tasks/{task_id}.md")


def test_declared_namespace_tags_are_accepted_on_create(desk: Desk) -> None:
    """Los espacios sembrados (formato §9) no necesitan declaración previa."""
    import json

    desk.run(
        "add",
        "task",
        json.dumps(
            {
                "title": "Con tags",
                "goal": "g",
                "scope": "s",
                "validation": ["v"],
                "task_type": "task.code",
                "tags": ["system:demo"],
            }
        ),
    )
    assert "system:demo" in desk.text("desk/tasks/task-con-tags.md")
