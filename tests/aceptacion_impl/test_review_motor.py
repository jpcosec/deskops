"""El revisor de preflight y bundle se elige: --engine, review_engine en desk/config.json, o Haiku.

Especificación: pedido de specIR (17-12) tras el corte; el motor había quedado fijo en pi + DeepSeek.
"""

from __future__ import annotations

import json
from pathlib import Path

from conftest import Desk


def _manifest(desk: Desk, out: str) -> dict:
    run_dir = next(line.split(": ", 1)[1] for line in out.splitlines() if line.startswith("run_dir: "))
    return json.loads((desk.root / run_dir / "manifest.json").read_text(encoding="utf-8"))


def test_sin_motor_usa_haiku(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    task_id = desk.add_task("Motor por defecto")
    out = desk.run("review", "preflight", task_id, env_extra=fake_pi_env).stdout
    manifest = _manifest(desk, out)
    assert manifest["profile"] == "runtime-claude-haiku-reviewer"
    assert manifest["binary"] == "claude" and "--tools" in manifest["argv"]


def test_engine_y_config_eligen_el_perfil(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    task_id = desk.add_task("Motor elegido")
    engine = ("--engine", "runtime-pi-deepseek-flash")
    out = desk.run("review", "preflight", task_id, *engine, env_extra=fake_pi_env).stdout
    assert _manifest(desk, out)["binary"] == "pi"

    config = desk.root / "desk" / "config.json"
    data = json.loads(config.read_text(encoding="utf-8")) if config.is_file() else {}
    config.write_text(json.dumps({**data, "review_engine": "runtime-pi-deepseek-flash"}), encoding="utf-8")
    out = desk.run("review", "bundle", task_id, env_extra=fake_pi_env).stdout
    assert _manifest(desk, out)["profile"] == "runtime-pi-deepseek-flash"


def test_motor_inexistente_falla_nombrandolo(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    task_id = desk.add_task("Motor inexistente")
    engine = ("--engine", "runtime-no-existe")
    result = desk.run("review", "preflight", task_id, *engine, env_extra=fake_pi_env, expect=None)
    assert result.returncode != 0
    assert "runtime-no-existe" in result.stdout + result.stderr
    assert not Path(desk.root / "desk" / "reviews" / task_id).exists() or not list(
        (desk.root / "desk" / "reviews" / task_id).glob("preflight-*.md")
    )
