"""Aceptación de review, dispatch prompt, integrate, doctor y view."""

from __future__ import annotations

import json
import shutil
import subprocess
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


# ------------------------------------------------------------------ dispatch prompt
def test_dispatch_only_prompt_writes_the_prompt_without_launching(desk: Desk) -> None:
    task_id = desk.add_task("Dispatch thing")
    config_path = desk.root / "desk" / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["dispatch"] = {
        "project": "proj",
        "workspace": str(desk.root.parent),
        "templates_dir": str(desk.root.parent / "templates"),
        "context_file": str(desk.root.parent / "context.json"),
        "roles": {
            role: {
                "role": f"role-{role}",
                "harness": "claude",
                "model_alias": "medium",
                "harness_auth": "oauth-token",
            }
            for role in ("executor", "tester")
        },
    }
    config_path.write_text(json.dumps(config), encoding="utf-8")

    desk.run("dispatch", "start", "executor", "--task", task_id, "--only-prompt")

    prompts = list((desk.root / "runs" / "subagents").glob("exec-*/prompt.md"))
    assert len(prompts) == 1
    text = prompts[0].read_text(encoding="utf-8")
    assert f"Task-Id: {task_id}" in text and task_id in text
    assert not (prompts[0].parent / "run.md").exists()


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


# ------------------------------------------------------------------ integrate
def test_integrate_dry_run_runs_the_gates_and_pushes_nothing(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    """Journey completo: átomo + tarea de código cerrada; integrate --dry-run no toca el remoto."""
    desk.run(
        "add",
        "atom",
        "--title",
        "Integrate evidence",
        "--five-wh-one-plus",
        "what",
        "--answer",
        "La integración se ejercita contra un remoto bare.",
    )
    task_id = desk.add_task("Foo", task_type="task.code")
    desk.run("review", "preflight", task_id, "--run", "acc-int", env_extra=fake_pi_env)
    desk.run(
        "review",
        "dispose",
        f"review-{task_id}-preflight-1",
        "--verdict",
        "accepted",
        "--reason",
        "sin ambigüedad",
    )
    desk.run("review", "bundle", task_id, "--run", "acc-int", env_extra=fake_pi_env)
    desk.run(
        "review",
        "dispose",
        f"review-{task_id}-bundle-1",
        "--verdict",
        "accepted",
        "--reason",
        "sin ambigüedad",
    )
    (desk.root / "tests").mkdir(exist_ok=True)
    (desk.root / "tests" / "test_smoke.py").write_text("def test_smoke():\n    assert True\n", encoding="utf-8")
    desk.git("add", "-A")
    desk.git("commit", "-q", "-m", "base")

    remote = desk.root.parent / "remote.git"
    assert subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], cwd=desk.root).returncode == 0
    desk.git("push", "-q", str(remote), "HEAD:main")
    remote_head = subprocess.run(
        ["git", "-C", str(remote), "rev-parse", "main"], capture_output=True, text=True
    ).stdout.strip()

    desk.run("advance", "task", task_id)
    desk.run("advance", "task", task_id)
    (desk.root / "feature.py").write_text("VALUE = 1\n", encoding="utf-8")
    desk.git("add", "feature.py")
    desk.git("commit", "-q", "-m", "feature")
    code = desk.git("rev-parse", "HEAD")
    atom_path = "desk/atoms/atom-integrate-evidence.md"
    desk.run(
        "edit",
        "task",
        task_id,
        "references",
        json.dumps([atom_path, "pytest tests/test_smoke.py::test_smoke", code]),
    )
    desk.run("edit", "task", task_id, "files", json.dumps([atom_path]))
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
        "desk",
        ".sldb",
    )
    tip = desk.git("rev-parse", "HEAD")

    config_path = desk.root / "desk" / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["queue_min_available_gb"] = 0
    config["queue_max_psi_avg60"] = 101
    config["integrate"] = {"remote_url": str(remote), "branch": "main", "suite": ["sh", "-c", "exit 0"]}
    config_path.write_text(json.dumps(config), encoding="utf-8")
    tmpdir = desk.root.parent / "integrate-tmp"
    tmpdir.mkdir(exist_ok=True)

    result = desk.run("integrate", "--task", task_id, "--dry-run", env_extra={"TMPDIR": str(tmpdir)})

    assert f"git push origin {code}:main" in result.stdout
    assert f"git push origin {tip}:main" in result.stdout
    after = subprocess.run(
        ["git", "-C", str(remote), "rev-parse", "main"], capture_output=True, text=True
    ).stdout.strip()
    assert after == remote_head
