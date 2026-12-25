"""C6: la pregunta a una persona (ask/answer) y la decisión liviana (decide), por el CLI.

Especificación: desk/spec (pregunta a una persona, decisión liviana) y la tarea C6: una pregunta
respondida deja su respuesta en la tarea y se borra cuando la tarea avanza; una abierta queda;
una decisión se borra al cerrar su tarea y, si es durable, antes queda como átomo.
"""

from __future__ import annotations

import json

from conftest import Desk
from test_acceptance_tasks import URL, _advance_to_closeout, _preflight_accepted


def _json(desk: Desk, *argv: str) -> dict:
    return json.loads(desk.run(*argv, "--format", "json").stdout)


def test_una_pregunta_respondida_queda_en_la_tarea_y_se_borra_al_avanzar(
    desk: Desk, fake_pi_env: dict[str, str]
) -> None:
    task_id = desk.add_task("Con pregunta", references=[URL])
    asked = _json(desk, "ask", task_id, "¿Usamos Haiku o Sonnet?", "--options", "Haiku", "--options", "Sonnet")
    assert asked["status"] == "open" and asked["options"] == ["Haiku", "Sonnet"]
    still_open = _json(desk, "ask", task_id, "¿Y el nombre?")

    answered = _json(desk, "answer", asked["id"], "--text", "Haiku", "--by", "JP")
    assert answered["status"] == "answered" and answered["answered_by"] == "JP"
    assert f"respuesta: {asked['id']}: Haiku" in desk.text(f"desk/tasks/{task_id}.md")

    _preflight_accepted(desk, task_id, fake_pi_env)
    moved = _json(desk, "advance", "task", task_id)
    assert moved["retired_questions"] == [asked["path"]]
    assert not (desk.root / asked["path"]).exists()
    assert (desk.root / still_open["path"]).is_file(), "una pregunta abierta no se borra"


def test_una_decision_durable_queda_como_atomo_y_se_borra_al_cerrar(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    task_id = desk.add_task("Con decisiones", references=[URL])
    durable = _json(
        desk,
        "decide",
        task_id,
        "Las preguntas viven en desk/questions",
        "--context",
        "Hacía falta un lugar",
        "--alternatives",
        "desk/inbox",
        "--durable",
    )
    passing = _json(desk, "decide", task_id, "Probar primero con un desk chico")
    desk.git("add", durable["path"], passing["path"], ".sldb/store.yaml")
    desk.git("commit", "-q", "-m", "decisiones")

    _advance_to_closeout(desk, task_id, fake_pi_env)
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

    assert not (desk.root / durable["path"]).exists() and not (desk.root / passing["path"]).exists()
    atom = desk.root / "desk" / "atoms" / "atom-las-preguntas-viven-en-desk-questions.md"
    assert atom.is_file()
    text = atom.read_text(encoding="utf-8")
    assert "Hacía falta un lugar" in text and "desk/inbox" in text
    assert not list((desk.root / "desk" / "atoms").glob("atom-probar-primero*.md"))
    committed = desk.git("show", "--name-status", "--format=", "HEAD")
    assert f"D\t{durable['path']}" in committed and "atom-las-preguntas-viven-en-desk-questions.md" in committed
