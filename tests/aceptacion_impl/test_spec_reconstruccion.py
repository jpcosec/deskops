"""Tests nuevos desde la especificación (docs/reconstruccion/), por el CLI.

Cubre comportamientos que la suite portada no cubría o que solo cubrían tests internos:
la compuerta de activación por tipo (ciclo-de-vida.md §Activación y formato.md §11), que los
recibos valen solo intactos (§4), «declaró X; encontré Y» (§Cierre y evidencia), los trailers
del commit de cierre (formato.md §6), la `revision` de las vistas (superficies.md §3) y las
escrituras transaccionales (operaciones.md: o se aplica todo o no se aplica nada).
"""

from __future__ import annotations

import hashlib
import json
import re

import pytest
from conftest import Desk


def _accept(desk: Desk, review_id: str) -> None:
    desk.run("review", "dispose", review_id, "--verdict", "accepted", "--reason", "aceptado en el test")


def _fake_review(desk: Desk, task_id: str, kind: str, fake_pi_env: dict[str, str]) -> str:
    """`review preflight|bundle` con el pi falso y veredicto aceptado; devuelve el id del recibo."""
    result = desk.run("review", kind, task_id, "--run", f"acc-{kind}", env_extra=fake_pi_env)
    match = re.search(r"^review: (\S+)$", result.stdout, re.MULTILINE)
    assert match, result.stdout + result.stderr
    _accept(desk, match.group(1))
    return match.group(1)


def _state(desk: Desk, task_id: str) -> tuple[str, str]:
    text = desk.text(f"desk/tasks/{task_id}.md")
    status = next(line.split(":", 1)[1].strip() for line in text.splitlines() if line.startswith("status:"))
    node = next(line.split(":", 1)[1].strip() for line in text.splitlines() if line.startswith("current_node:"))
    return status, node


def _docs_task(desk: Desk, title: str, *, with_commit_ref: bool = True) -> str:
    """Tarea task.docs con referencias a un documento existente y (opcional) al commit semilla."""
    (desk.root / "doc.md").write_text("documento de evidencia\n", encoding="utf-8")
    references = ["doc.md"]
    if with_commit_ref:
        references.append(desk.git("rev-parse", "HEAD"))
    return desk.add_task(title, task_type="task.docs", references=references)


# ------------------------------------------------------------------ activación por tipo

def test_activation_without_receipts_is_blocked_and_task_does_not_move(desk: Desk) -> None:
    """ciclo-de-vida §Activación: sin el recibo del tipo, avanzar falla nombrando la compuerta
    y la tarea queda draft en ritual-execution, sin historia."""
    task_id = _docs_task(desk, "Sin recibos")
    result = desk.run("advance", "task", task_id, expect=None)
    assert result.returncode == 1
    assert "rule-activation-task-docs" in result.stdout + result.stderr
    assert "preflight" in result.stdout + result.stderr
    assert _state(desk, task_id) == ("draft", "ritual-execution")
    assert "task_hands_to_testing" not in desk.text(f"desk/tasks/{task_id}.md").split("references:")[0]


def test_activation_docs_requires_a_non_human_engine_receipt(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    """Un preflight humano aceptado no activa task.docs (engine != human); el de un motor, sí."""
    task_id = _docs_task(desk, "Motor requerido")
    desk.run(
        "review",
        "record",
        task_id,
        "--kind",
        "preflight",
        "--operator",
        "Ana",
        "--evidence",
        f"desk/tasks/{task_id}.md",
        "--reason",
        "leí el contrato sin modelo",
    )
    _accept(desk, f"review-{task_id}-preflight-1")
    blocked = desk.run("advance", "task", task_id, expect=None)
    assert blocked.returncode == 1
    assert "human" in blocked.stdout + blocked.stderr
    assert _state(desk, task_id) == ("draft", "ritual-execution")

    _fake_review(desk, task_id, "preflight", fake_pi_env)
    desk.run("advance", "task", task_id)
    assert _state(desk, task_id) == ("active", "ritual-testing")
    assert "- task_hands_to_testing" in desk.text(f"desk/tasks/{task_id}.md")


def test_activation_code_requires_preflight_and_bundle(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    """formato §11: task.code pide preflight **y** bundle de un motor; con uno solo no avanza."""
    task_id = desk.add_task("Codigo completo", task_type="task.code")
    _fake_review(desk, task_id, "preflight", fake_pi_env)
    blocked = desk.run("advance", "task", task_id, expect=None)
    assert blocked.returncode == 1
    assert "bundle" in blocked.stdout + blocked.stderr

    _fake_review(desk, task_id, "bundle", fake_pi_env)
    desk.run("advance", "task", task_id)
    assert _state(desk, task_id) == ("active", "ritual-testing")


def test_activation_decision_requires_only_an_owner_receipt(desk: Desk) -> None:
    """formato §11: task.decision se activa con un recibo `owner` aceptado, sin motor."""
    task_id = desk.add_task("Decision", task_type="task.decision")
    desk.run("review", "record", task_id, "--kind", "owner", "--reason", "aprobado por el dueño")
    _accept(desk, f"review-{task_id}-owner-1")
    desk.run("advance", "task", task_id)
    assert _state(desk, task_id) == ("active", "ritual-testing")


def test_activation_blocked_when_a_dependency_is_not_closed(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    """Todas las activaciones exigen las dependencias cerradas (modelo.md §1)."""
    first = desk.add_task("Primera", task_type="task.docs")
    second = desk.add_task("Segunda", task_type="task.docs")
    desk.run("edit", "task", second, "depends_on", json.dumps([first]))
    _fake_review(desk, second, "preflight", fake_pi_env)
    blocked = desk.run("advance", "task", second, expect=None)
    assert blocked.returncode == 1
    assert "depends_on" in blocked.stdout + blocked.stderr


def test_receipt_stops_being_intact_when_the_contract_changes(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    """formato §4: el recibo vale atado al hash de contrato; cambiar el goal lo invalida."""
    task_id = desk.add_task("Cambia el objetivo", task_type="task.docs")
    _fake_review(desk, task_id, "preflight", fake_pi_env)
    desk.run("edit", "task", task_id, "goal", "un objetivo distinto")
    blocked = desk.run("advance", "task", task_id, expect=None)
    assert blocked.returncode == 1
    assert "intact" in blocked.stdout + blocked.stderr
    assert _state(desk, task_id) == ("draft", "ritual-execution")


def test_non_contract_change_keeps_the_receipt_intact(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    """formato §4/§13: cambiar un campo fuera del contrato (tags) no invalida el recibo."""
    task_id = desk.add_task("Cambia solo tags", task_type="task.docs")
    _fake_review(desk, task_id, "preflight", fake_pi_env)
    desk.run("edit", "task", task_id, "tags", '["system:demo"]')
    desk.run("advance", "task", task_id)
    assert _state(desk, task_id) == ("active", "ritual-testing")


def test_review_status_reports_the_stale_receipt_without_a_model(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    """operaciones §Revisar: `review status` compara entradas sin llamar a ningún modelo y
    dice qué recibos quedaron viejos."""
    task_id = desk.add_task("Recibo viejo", task_type="task.docs")
    _fake_review(desk, task_id, "preflight", fake_pi_env)
    desk.run("edit", "task", task_id, "goal", "otro objetivo")
    result = desk.run("review", "status", task_id)
    assert f"{task_id}/preflight" in result.stdout
    assert "stale" in result.stdout


def test_hands_to_closeout_requires_validation(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    """ciclo-de-vida: la transición a cierre exige `validation` no vacía."""
    desk.run(
        "add",
        "task",
        json.dumps(
            {"title": "Sin validation", "goal": "g", "scope": "s", "task_type": "task.docs", "validation": []}
        ),
    )
    task_id = "task-sin-validation"
    _fake_review(desk, task_id, "preflight", fake_pi_env)
    desk.run("advance", "task", task_id)
    blocked = desk.run("advance", "task", task_id, expect=None)
    assert blocked.returncode == 1
    assert _state(desk, task_id) == ("active", "ritual-testing")


def test_back_to_execution_requires_a_reason(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    """Volver atrás es manual: sin motivo no se mueve; con motivo vuelve a ejecución."""
    task_id = _docs_task(desk, "Vuelve atras")
    _fake_review(desk, task_id, "preflight", fake_pi_env)
    desk.run("advance", "task", task_id)
    blocked = desk.run("advance", "task", task_id, "--back", expect=None)
    assert blocked.returncode != 0
    assert "--back needs --reason" in blocked.stderr + blocked.stdout
    desk.run("advance", "task", task_id, "--back", "--reason", "bloqueada: falta una decisión")
    assert _state(desk, task_id) == ("active", "ritual-execution")


def test_next_shows_the_gate_without_mutating(desk: Desk) -> None:
    """ciclo-de-vida: «¿qué sigue?» no cambia nada y nombra el rito actual."""
    task_id = desk.add_task("Que sigue", task_type="task.docs")
    before = hashlib.sha256((desk.root / "desk/tasks" / f"{task_id}.md").read_bytes()).hexdigest()
    result = desk.run("next", task_id)
    assert "ritual-execution" in result.stdout
    after = hashlib.sha256((desk.root / "desk/tasks" / f"{task_id}.md").read_bytes()).hexdigest()
    assert after == before
    assert _state(desk, task_id) == ("draft", "ritual-execution")


# ------------------------------------------------------------------ cierre y evidencia

def _task_at_closeout(desk: Desk, fake_pi_env: dict[str, str], *, with_commit_ref: bool = True) -> str:
    task_id = _docs_task(desk, "Lista para cerrar", with_commit_ref=with_commit_ref)
    _fake_review(desk, task_id, "preflight", fake_pi_env)
    desk.run("advance", "task", task_id)
    desk.run("advance", "task", task_id)
    assert _state(desk, task_id) == ("ready_for_closeout", "ritual-closeout")
    return task_id


def test_closeout_verify_reports_declared_and_found(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    """El reporte siempre dice «esta tarea declaró X; encontré Y», escribe recibos evidence
    y no hace commit (ciclo-de-vida §Cierre y evidencia)."""
    task_id = _task_at_closeout(desk, fake_pi_env, with_commit_ref=False)
    head_before = desk.git("rev-parse", "HEAD")
    result = desk.run("closeout", "verify", "--task", task_id, expect=None)
    assert result.returncode == 1
    assert "esta tarea declaró commit, document; encontré document" in result.stderr + result.stdout
    report = json.loads(result.stdout[result.stdout.index("{") :])
    assert report["declared"] == ["commit", "document"]
    assert report["found"] == ["document"]
    assert report["ok"] is False
    assert desk.git("rev-parse", "HEAD") == head_before
    reviews = desk.root / "desk" / "reviews" / task_id
    assert (reviews / "evidence-document-1.md").is_file()
    assert (reviews / "evidence-commit-1.md").is_file()


def test_closeout_commit_without_verify_receipts_is_blocked(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    """La regla de cierre exige los recibos evidence de verify, aceptados e intactos."""
    task_id = _task_at_closeout(desk, fake_pi_env)
    head_before = desk.git("rev-parse", "HEAD")
    result = desk.run("closeout", "commit", "--task", task_id, "--no-run", "--reason", "prueba", expect=None)
    assert result.returncode == 1
    assert (desk.root / "desk/tasks" / f"{task_id}.md").is_file()
    assert desk.git("rev-parse", "HEAD") == head_before


def test_closeout_commit_trailers_and_only_its_own_files(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    """El commit de cierre lleva los trailers del sistema (formato §6) y solo incluye lo que
    escribió el cierre: la tarea, los recibos y su registro, nunca trabajo ajeno sin commitear."""
    task_id = _task_at_closeout(desk, fake_pi_env)
    (desk.root / "sucio.txt").write_text("trabajo de otra sesión\n", encoding="utf-8")
    (desk.root / "seed.txt").write_text("cambio ajeno sin commitear\n", encoding="utf-8")

    desk.run("closeout", "verify", "--task", task_id)
    desk.run("closeout", "commit", "--task", task_id, "--no-run", "--reason", "prueba")

    message = desk.git("log", "-1", "--format=%B")
    assert message.splitlines()[0] == f"closeout: {task_id}"
    assert f"Task-Id: {task_id}" in message
    assert "Closeout-Mode: manual" in message
    assert "Closeout-Reason: prueba" in message
    assert f"Reviews-Path: desk/reviews/{task_id}" in message

    assert not (desk.root / "desk/tasks" / f"{task_id}.md").exists()
    assert (desk.root / "desk/reviews" / task_id).is_dir()

    committed = desk.git("show", "--name-only", "--format=", "HEAD").split()
    assert "sucio.txt" not in committed and "seed.txt" not in committed
    status = desk.git("status", "--porcelain")
    assert "sucio.txt" in status and "seed.txt" in status


def test_closeout_supersede_leaves_its_trailers_and_removes_the_task(desk: Desk) -> None:
    """Supersede: motivo + referencia que exista; commit con status superseded (ciclo-de-vida)."""
    task_id = desk.add_task("Obsoleta", task_type="task.docs")
    (desk.root / "doc.md").write_text("quedó\n", encoding="utf-8")

    blocked = desk.run(
        "closeout", "supersede", "--task", task_id, "--reason", "ya no existe", "--ref", "no-existe.txt", expect=None
    )
    assert blocked.returncode == 1
    assert (desk.root / "desk/tasks" / f"{task_id}.md").is_file()

    desk.run("closeout", "supersede", "--task", task_id, "--reason", "ya no existe", "--ref", "doc.md")
    assert not (desk.root / "desk/tasks" / f"{task_id}.md").exists()
    message = desk.git("log", "-1", "--format=%B")
    assert f"Task-Id: {task_id}" in message
    assert "Closeout-Mode: superseded" in message
    assert "Closeout-Reason: ya no existe" in message


# ------------------------------------------------------------------ vistas: revision (ETag)

def test_task_view_revision_is_stable_and_changes_with_the_task(desk: Desk) -> None:
    """superficies §3: la vista de tarea expone `revision` (ETag) y `contract`; sin cambios es
    estable y un cambio en la tarea la cambia."""
    task_id = desk.add_task("Con revision", task_type="task.docs")
    first = json.loads(desk.run("view", "task", task_id, "--format", "json").stdout)
    assert first["contract"]
    assert first["revision"]
    again = json.loads(desk.run("view", "task", task_id, "--format", "json").stdout)
    assert again["revision"] == first["revision"]

    desk.run("edit", "task", task_id, "goal", "otro objetivo")
    changed = json.loads(desk.run("view", "task", task_id, "--format", "json").stdout)
    assert changed["revision"] != first["revision"]
    assert changed["task"]["id"] == task_id
    assert changed["task"]["gates_total"] >= 1


# ------------------------------------------------------------------ crear: validaciones y transacción

def test_create_with_undeclared_tag_namespace_writes_nothing(desk: Desk) -> None:
    """operaciones: una escritura inválida se rechaza entera; el error dice cómo declararlo."""
    result = desk.run(
        "add",
        "task",
        json.dumps(
            {
                "title": "Tag malo",
                "goal": "g",
                "scope": "s",
                "validation": ["v"],
                "task_type": "task.code",
                "tags": ["ruta-critica:1"],
            }
        ),
        expect=None,
    )
    assert result.returncode == 1
    assert "deskops atoms add-namespace ruta-critica" in result.stderr + result.stdout
    assert not (desk.root / "desk/tasks/task-tag-malo.md").exists()


def test_create_with_an_unknown_evidence_kind_is_refused(desk: Desk) -> None:
    """`closeout_evidence` usa un vocabulario cerrado (modelo.md §1)."""
    result = desk.run(
        "add", "task", "--title", "Evidencia mala", "--goal", "g", "--scope", "s", "--validation", "v",
        "--task-type", "task.docs", "--evidence", "bogus", expect=None,
    )
    assert result.returncode == 1
    assert not (desk.root / "desk/tasks/task-evidencia-mala.md").exists()


@pytest.mark.xfail(
    strict=True,
    reason="el paquete viejo crea la tarea sin --goal (sección Goal vacía) aunque modelo.md lo "
    "declara obligatorio y operaciones.md exige el objetivo al crear; deskops2 lo tiene que rechazar",
)
def test_create_without_goal_is_refused(desk: Desk) -> None:
    result = desk.run(
        "add", "task", "--title", "Sin goal", "--scope", "s", "--validation", "v", "--task-type", "task.code",
        expect=None,
    )
    assert result.returncode == 1
    assert not (desk.root / "desk/tasks/task-sin-goal.md").exists()
