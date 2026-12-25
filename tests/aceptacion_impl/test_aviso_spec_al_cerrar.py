"""El cierre de una tarea con ``spec:<id>`` en references avisa al inbox de specIR (contrato M6 de specIR).

Especificación: desk/drawer/plans/aviso-a-specir-al-cerrar.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from conftest import CLI, Desk
from test_acceptance_tasks import URL, _advance_to_closeout


def _specir_desk(desk: Desk, tmp_path: Path) -> Path:
    target = tmp_path / "specir-repo"
    target.mkdir()
    subprocess.run(["git", "init", "-q", str(target)], check=True, capture_output=True)
    init = subprocess.run([*CLI, "init", str(target)], cwd=target, capture_output=True, text=True)
    assert init.returncode == 0, init.stderr or init.stdout
    for argv in (["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"]):
        subprocess.run(["git", "-C", str(target), *argv], check=True, capture_output=True)
    desk.run("repo", "register", "specir", str(target))
    return target


def _close(desk: Desk, task_id: str) -> dict:
    desk.run("closeout", "verify", "--task", task_id)
    result = desk.run(
        "closeout",
        "commit",
        "--task",
        task_id,
        "--no-run",
        "--reason",
        "r",
        "--format",
        "json",
        "--paths",
        f"desk/tasks/{task_id}.md",
        f"desk/reviews/{task_id}",
    )
    return json.loads(result.stdout)


def test_cierre_con_spec_avisa(desk: Desk, fake_pi_env: dict[str, str], tmp_path: Path) -> None:
    target = _specir_desk(desk, tmp_path)
    task_id = desk.add_task("Implementa x", references=[URL, "spec:x"])
    _advance_to_closeout(desk, task_id, fake_pi_env)

    closed = _close(desk, task_id)

    assert closed["spec_notice"]["ok"] is True, closed["spec_notice"]
    notes = list((target / "desk" / "inbox").glob("*implementa-x*.md"))
    assert len(notes) == 1
    text = notes[0].read_text(encoding="utf-8")
    assert f"cerrada: {task_id}" in text
    # specIR's desk does not register the sender in the test: it goes by its project_identity
    sender = json.loads((desk.root / "desk" / "config.json").read_text(encoding="utf-8"))["project_identity"]
    for line in (
        f"task: {task_id}",
        f"commit: repo-{sender}:{closed['commit']}",
        "tests:",
        "materializations:",
        "implements:\n- x",
    ):
        assert line in text, line


def test_una_referencia_spec_invalida_no_deja_cerrar(desk: Desk, fake_pi_env: dict[str, str], tmp_path: Path) -> None:
    _specir_desk(desk, tmp_path)
    task_id = desk.add_task("Spec rota", references=[URL, "spec:con espacio"])
    _advance_to_closeout(desk, task_id, fake_pi_env)
    result = desk.run("closeout", "verify", "--task", task_id, expect=None)
    assert result.returncode != 0
    assert "Invalid spec reference" in result.stdout + result.stderr


def test_cierre_sin_spec_no_avisa(desk: Desk, fake_pi_env: dict[str, str], tmp_path: Path) -> None:
    target = _specir_desk(desk, tmp_path)
    task_id = desk.add_task("Sin spec", references=[URL])
    _advance_to_closeout(desk, task_id, fake_pi_env)

    closed = _close(desk, task_id)

    assert closed["spec_notice"] is None
    assert not list((target / "desk" / "inbox").glob("*.md"))
