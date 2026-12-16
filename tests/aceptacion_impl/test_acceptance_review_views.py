"""Aceptación de review, doctor y view (despacho e integrate quedan fuera: salen de deskops)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from conftest import Desk

REPO_ROOT = Path(__file__).resolve().parents[2]


# ------------------------------------------------------------------ review
def test_review_preflight_writes_attempt_and_receipt(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    task_id = desk.add_task("Review thing")

    result = desk.run("review", "preflight", task_id, "--run", "acc-run", env_extra=fake_pi_env)

    assert f"review: review-{task_id}-preflight-1" in result.stdout
    receipt = desk.root / "desk" / "reviews" / task_id / "preflight-1.md"
    assert receipt.is_file()
    attempts = list((desk.root / "runs" / "subagents").glob("*/context-review/*/preflight/*/attempt-*"))
    assert len(attempts) == 1 and (attempts[0] / "manifest.json").is_file()
    assert desk.find_doc(f"review-{task_id}-preflight-1")["model"] == "ReviewDoc"


def test_review_dispose_writes_the_verdict_on_the_receipt(desk: Desk) -> None:
    task_id = desk.add_task("Dispose thing")
    recorded = desk.run(
        "review",
        "record",
        task_id,
        "--kind",
        "preflight",
        "--operator",
        "Operador Aceptación",
        "--evidence",
        f"desk/tasks/{task_id}.md",
        "--reason",
        "leído el contrato",
    )
    review_id = next(line.split(": ", 1)[1] for line in recorded.stdout.splitlines() if line.startswith("review:"))

    desk.run("review", "dispose", review_id, "--verdict", "accepted", "--reason", "sin ambigüedad")

    receipt = desk.root / "desk" / "reviews" / task_id / "preflight-1.md"
    assert "accepted" in receipt.read_text(encoding="utf-8")


def test_review_node_writes_one_receipt_per_node(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    src = REPO_ROOT / "tests" / "fixtures" / "plans" / "gates-por-tipo"
    dest = desk.root / "desk" / "drawer" / "plans" / "gates-por-tipo"
    dest.mkdir(parents=True)
    for fixture in src.iterdir():
        shutil.copy(fixture, dest / fixture.name)

    result = desk.run("review", "node", "desk/drawer/plans/gates-por-tipo", "--run", "acc-node", env_extra=fake_pi_env)

    assert "review-deskops-gates-por-tipo-gc01-node-1" in result.stdout
    for node in ("root", "pc01", "gc01", "gc02", "gc03"):
        assert (desk.root / "desk" / "reviews" / f"deskops-gates-por-tipo-{node}" / "node-1.md").is_file()


# ------------------------------------------------------------------ doctor
def test_doctor_reports_a_fresh_desk_healthy(desk: Desk) -> None:
    result = desk.run("doctor")

    assert "Desk is healthy" in result.stdout


# ------------------------------------------------------------------ view
def test_view_board_lists_the_task(desk: Desk) -> None:
    task_id = desk.add_task("Visible thing")

    result = desk.run("view", "board", "--format", "json")

    payload = json.loads(result.stdout)
    ids = [card["id"] for column in payload["columns"] for card in column["tasks"]]
    assert task_id in ids


def test_view_inbox_lists_the_note(desk: Desk) -> None:
    desk.run("message", "send", "Cuerpo visible.", "--title", "Visible note")

    result = desk.run("view", "inbox", "--format", "json")

    payload = json.loads(result.stdout)
    assert [note["title"] for note in payload["notes"]] == ["Visible note"]


def test_view_drawer_lists_the_deferred_task(desk: Desk) -> None:
    task_id = desk.add_task("Deferred thing")
    desk.run("closeout", "defer", "--task", task_id, "--reason", "para después")

    result = desk.run("view", "drawer", "--format", "json")

    payload = json.loads(result.stdout)
    assert [item["id"] for item in payload["tasks"]] == [task_id]
