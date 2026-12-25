"""C4: `desk prune` borra en un commit los documentos de ejecución que terminaron, con su razón.

Especificación: desk/spec (DomainEntityDoc de ReviewDoc, RunDoc, CommentDoc, PillDoc) y la regla
de JP del 16-12: un documento de ejecución termina borrado, y ese borrado queda en git.
"""

from __future__ import annotations

import json

from conftest import Desk
from test_acceptance_tasks import URL, _advance_to_closeout


def _close(desk: Desk, task_id: str, env: dict[str, str]) -> None:
    _advance_to_closeout(desk, task_id, env)
    desk.run("closeout", "verify", "--task", task_id)
    desk.run(
        "closeout",
        "commit",
        "--task",
        task_id,
        "--no-run",
        "--reason",
        "cerrada en aceptación",
        "--paths",
        f"desk/tasks/{task_id}.md",
    )


def test_prune_borra_los_recibos_de_una_tarea_cerrada_en_un_commit(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    task_id = desk.add_task("Para podar", references=[URL])
    _close(desk, task_id, fake_pi_env)
    receipt = f"desk/reviews/{task_id}/preflight-1.md"
    assert (desk.root / receipt).is_file(), "closeout deja los recibos de su tarea; los borra prune"

    dry = json.loads(desk.run("desk", "prune", "--dry-run", "--format", "json").stdout)
    assert {"path": receipt, "reason": f"su tarea {task_id} cerró"} in dry["pruned"]
    assert (desk.root / receipt).is_file() and dry["commit"] == ""

    done = json.loads(desk.run("desk", "prune", "--format", "json").stdout)
    assert done["pruned"] == dry["pruned"]
    assert not (desk.root / receipt).exists()
    log = desk.git("show", "--name-status", "--format=%B", done["commit"])
    assert f"{receipt}: su tarea {task_id} cerró" in log
    assert f"D\t{receipt}" in log

    again = json.loads(desk.run("desk", "prune", "--format", "json").stdout)
    assert again["pruned"] == [] and again["commit"] == ""


def test_prune_no_toca_los_recibos_de_una_tarea_abierta(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    task_id = desk.add_task("Abierta")
    desk.run("review", "preflight", task_id, env_extra=fake_pi_env)
    dry = json.loads(desk.run("desk", "prune", "--dry-run", "--format", "json").stdout)
    assert not any(task_id in item["path"] for item in dry["pruned"])
