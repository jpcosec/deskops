"""Una regla propia del desk: ``desk update --apply`` la registra y ``doctor`` avisa si falta."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
POLICY = REPO / "docs" / "workflow-policy-reference.md"
NAME = "rule-activation-design-approved"
RULE_PATH = f"desk/lifecycle/{NAME}.md"
GATE = f"rules/{NAME}"
TASK_ID = "task-marca"


def _run(root: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(REPO)}  # el CLI de este checkout, no el instalado
    return subprocess.run(argv, cwd=root, capture_output=True, text=True, env=env)


def _deskops(root: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    return _run(root, sys.executable, "-m", "deskops", *argv)


def _ok(root: Path, *argv: str) -> dict:
    result = _deskops(root, *argv, "--format", "json")
    assert result.returncode == 0, result.stdout + result.stderr
    payload = json.loads(result.stdout)
    return payload.get("data", payload)


def _recipe() -> str:
    """La regla tal como la escribe la doc: el bloque markdown de "Marca de diseño aprobado"."""
    section = POLICY.read_text(encoding="utf-8").split("Marca de diseño aprobado", 1)[1]
    return re.search(r"```markdown\n(.*?)```", section, re.S).group(1)


def _desk(root: Path) -> None:
    assert _run(root, "git", "init", "-q", "-b", "main").returncode == 0
    result = _deskops(root, "init", ".")
    assert result.returncode == 0, result.stdout + result.stderr


def _advance(root: Path) -> str:
    result = _deskops(root, "advance", "task", TASK_ID)
    assert result.returncode != 0, result.stdout + result.stderr  # faltan preflight y bundle
    return result.stdout + result.stderr


def test_regla_propia_se_registra_y_exige_el_recibo_owner(tmp_path: Path) -> None:
    _desk(tmp_path)
    argv = ["add", "task", "--title", "marca", "--goal", "g", "--scope", "s"]
    result = _deskops(tmp_path, *argv, "--validation", "pytest", "--task-type", "task.code")
    assert result.returncode == 0, result.stdout + result.stderr
    rule = tmp_path / RULE_PATH
    rule.write_text(_recipe(), encoding="utf-8")
    written = rule.read_bytes()

    report = _ok(tmp_path, "desk", "update")
    assert any(RULE_PATH in item for item in report["divergences"])
    assert report["repaired"] == []
    alerts = [item for item in _ok(tmp_path, "doctor")["alerts"] if RULE_PATH in item]
    assert len(alerts) == 1 and "deskops desk update --apply" in alerts[0]
    assert GATE not in _advance(tmp_path)  # sin registrar, la puerta no existe

    applied = _ok(tmp_path, "desk", "update", "--apply")
    assert RULE_PATH in applied["repaired"]
    assert not any(RULE_PATH in item for item in applied["divergences"])
    assert rule.read_bytes() == written
    assert GATE in _advance(tmp_path)

    review = _ok(tmp_path, "review", "record", "--kind", "owner", TASK_ID)
    review_id = re.search(r"review-[\w-]+|owner-[\w-]+", json.dumps(review)).group(0)
    _ok(tmp_path, "review", "dispose", review_id, "--verdict", "accepted", "--reason", "diseño aprobado")
    assert GATE not in _advance(tmp_path)

    again = _ok(tmp_path, "desk", "update", "--apply")
    assert again["repaired"] == [] and again["changed"] is False
    assert not any(RULE_PATH in item for item in _ok(tmp_path, "doctor")["alerts"])


def test_regla_que_sldb_rechaza_queda_listada_con_su_razon(tmp_path: Path) -> None:
    _desk(tmp_path)
    (tmp_path / "desk" / "lifecycle" / "rule-rota.md").write_text("no es una regla\n", encoding="utf-8")

    report = _ok(tmp_path, "desk", "update", "--apply")

    assert any(
        item.startswith("desk/lifecycle/rule-rota.md is not registered as RuleDoc:") for item in report["divergences"]
    )
    assert "desk/lifecycle/rule-rota.md" not in report["repaired"]
