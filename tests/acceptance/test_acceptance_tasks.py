"""Aceptación del núcleo: tareas (add/edit/next/advance/bind) y los cinco modos de closeout.

Cada test corre deskops como subproceso contra el desk temporal y aserta sobre el efecto:
el documento en el store, los archivos y el ``git log`` —nunca sobre el texto de salida
salvo para ubicar el id creado.
"""

from __future__ import annotations

import json

from conftest import Desk

URL = "https://example.com/tarea-externa"


def _preflight_accepted(desk: Desk, task_id: str, env_extra: dict[str, str] | None = None) -> str:
    """Recibo preflight de motor (``review preflight`` con el ``pi`` falso) dispuesto
    aceptado, para poder avanzar: un recibo ``engine: human`` ya no cumple la regla
    de activación (N9)."""
    result = desk.run(
        "review",
        "preflight",
        task_id,
        "--run",
        "acc-preflight",
        env_extra=env_extra,
    )
    review_id = next(line.split(": ", 1)[1] for line in result.stdout.splitlines() if line.startswith("review:"))
    desk.run("review", "dispose", review_id, "--verdict", "accepted", "--reason", "sin ambigüedad")
    return review_id


def _advance_to_closeout(desk: Desk, task_id: str, env_extra: dict[str, str] | None = None) -> None:
    _preflight_accepted(desk, task_id, env_extra)
    desk.run("advance", "task", task_id)
    desk.run("advance", "task", task_id)


# ------------------------------------------------------------------ tareas
def test_add_task_creates_the_bundle_on_the_board(desk: Desk) -> None:
    board_before = desk.text("desk/tasks/Board.md")
    task_id = desk.add_task("Fix thing", references=[URL])

    path = desk.root / "desk" / "tasks" / f"{task_id}.md"
    assert path.is_file()
    assert f"id: {task_id}" in desk.text(f"desk/tasks/{task_id}.md")
    # On the computed board: Board.md is not rewritten, the view lists the task.
    assert desk.text("desk/tasks/Board.md") == board_before
    assert task_id in desk.run("view", "board", "--format", "json").stdout
    doc = desk.find_doc(task_id)
    assert doc["path"] == f"desk/tasks/{task_id}.md"


def test_edit_task_updates_one_field(desk: Desk) -> None:
    task_id = desk.add_task("Edit me")

    desk.run("edit", "task", task_id, "goal", "Objetivo nuevo de aceptación")

    text = desk.text(f"desk/tasks/{task_id}.md")
    assert "Objetivo nuevo de aceptación" in text
    assert desk.find_doc(task_id)["doc"] == task_id


def test_next_reports_without_mutating(desk: Desk) -> None:
    task_id = desk.add_task("Next thing")
    path = desk.root / "desk" / "tasks" / f"{task_id}.md"
    before = path.read_text(encoding="utf-8")

    result = desk.run("next", task_id)

    assert task_id in result.stdout
    assert path.read_text(encoding="utf-8") == before


def test_advance_moves_the_task_to_testing(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    task_id = desk.add_task("Advance me")
    _preflight_accepted(desk, task_id, fake_pi_env)

    desk.run("advance", "task", task_id, env_extra=fake_pi_env)

    text = desk.text(f"desk/tasks/{task_id}.md")
    assert "current_node: ritual-testing" in text
    assert "status: active" in text


def test_bind_pill_records_the_pill_on_the_task(desk: Desk) -> None:
    task_id = desk.add_task("Bind thing")
    desk.run(
        "add",
        "pill",
        "--title",
        "Guardrail: clean layers",
        "--what",
        "qué",
        "--why",
        "por qué",
        "--when",
        "cuándo",
        "--where",
        "dónde",
        "--how",
        "cómo",
        "--how-not",
        "cómo no",
    )
    pill_id = "pill-guardrail-clean-layers"

    desk.run("bind", "pill", task_id, pill_id)

    assert pill_id in desk.text(f"desk/tasks/{task_id}.md")
    assert desk.find_doc(pill_id)["path"] == f"desk/contexts/{pill_id}.md"


# ------------------------------------------------------------------ closeout verify
def test_closeout_verify_writes_the_evidence_receipt(desk: Desk) -> None:
    task_id = desk.add_task("Verify thing", references=[URL])

    result = desk.run("closeout", "verify", "--task", task_id)

    report = json.loads(result.stdout)
    assert report["ok"] is True
    assert report["declared"] == ["external"] and report["found"] == ["external"]
    receipt = desk.root / "desk" / "reviews" / task_id / "evidence-external-1.md"
    assert receipt.is_file()
    assert desk.find_doc(f"review-{task_id}-evidence-external-1")["model"] == "ReviewDoc"


# ------------------------------------------------------------------ closeout commit
def test_closeout_commit_closes_with_a_trailers_commit(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    task_id = desk.add_task("Commit thing", references=[URL])
    _advance_to_closeout(desk, task_id, fake_pi_env)
    desk.run("closeout", "verify", "--task", task_id)

    desk.run(
        "closeout",
        "commit",
        "--task",
        task_id,
        "--no-run",
        "--reason",
        "cerrado en aceptación",
        "--paths",
        f"desk/tasks/{task_id}.md",
        f"desk/reviews/{task_id}",
        "desk/tasks/Board.md",
    )

    assert not (desk.root / "desk" / "tasks" / f"{task_id}.md").exists()
    message = desk.git("log", "-1", "--format=%B")
    assert f"closeout: {task_id}" in message
    assert f"Task-Id: {task_id}" in message
    assert "Closeout-Mode: manual" in message
    assert task_id not in desk.run("view", "board", "--format", "json").stdout


# ------------------------------------------------------------------ closeout supersede
def test_closeout_supersede_closes_in_one_commit(desk: Desk) -> None:
    task_id = desk.add_task("Supersede thing")
    ref = desk.git("rev-parse", "HEAD")

    desk.run("closeout", "supersede", "--task", task_id, "--reason", "el tema ya no existe", "--ref", ref)

    assert not (desk.root / "desk" / "tasks" / f"{task_id}.md").exists()
    message = desk.git("log", "-1", "--format=%B")
    assert "Closeout-Mode: superseded" in message
    assert "Closeout-Reason: el tema ya no existe" in message
    assert f"Closeout-Ref: {ref}" in message


# ------------------------------------------------------------------ closeout resolved-by
def test_closeout_resolved_by_closes_in_one_commit(desk: Desk) -> None:
    task_id = desk.add_task("Resolved thing")
    ref = desk.git("rev-parse", "HEAD")

    desk.run("closeout", "resolved-by", "--task", task_id, "--reason", "ya entró en el historial", "--ref", ref)

    assert not (desk.root / "desk" / "tasks" / f"{task_id}.md").exists()
    message = desk.git("log", "-1", "--format=%B")
    assert "Closeout-Mode: resolved-by" in message
    assert f"Closeout-Ref: {ref}" in message


# ------------------------------------------------------------------ closeout retire
def _write_legacy_task(desk: Desk, task_id: str) -> None:
    """Una tarea legada (resuelta antes del ciclo ritual) ya commiteada y en el Board.

    Es el estado que ``retire`` existe para limpiar: ninguna ruta del CLI actual produce
    ese estado (``edit task status`` lo prohíbe y ``closeout defer`` mueve la tarea al
    drawer, donde retire no la encuentra), así que el arreglo escribe el archivo legado.
    """
    path = desk.root / "desk" / "tasks" / f"{task_id}.md"
    path.write_text(
        f"""---
id: "{task_id}"
status: resolved
summary: ''
tags: []
references: []
depends_on: []
pills: []
files: []
task_type: implementation
atoms: []
---

# Legacy thing

## Rationale

Resuelta antes del ciclo ritual.
""",
        encoding="utf-8",
    )
    (desk.root / "desk" / "tasks" / "Board.md").write_text(
        f"""---
id: board-tasks
scope: desk
tasks:
- desk/tasks/{task_id}.md
pills: []
rituals: []
tags: []
---

# Repo Board

## Purpose

Route the active task.
""",
        encoding="utf-8",
    )
    desk.git("add", "desk/tasks")
    desk.git("commit", "-q", "-m", "tarea legada")


def test_closeout_retire_removes_a_legacy_task(desk: Desk) -> None:
    _write_legacy_task(desk, "task-legacy-thing")
    ref = desk.git("rev-parse", "HEAD")

    desk.run(
        "closeout",
        "retire",
        "--task",
        "task-legacy-thing",
        "--reason",
        "resuelta antes del ciclo ritual",
        "--ref",
        ref,
    )

    assert not (desk.root / "desk" / "tasks" / "task-legacy-thing.md").exists()
    assert "task-legacy-thing" not in desk.run("view", "board", "--format", "json").stdout
    message = desk.git("log", "-1", "--format=%B")
    assert "Closeout-Mode: legacy-resolved" in message
    assert f"Closeout-Ref: {ref}" in message
