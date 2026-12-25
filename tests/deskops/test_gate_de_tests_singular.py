"""El gate de tests del closeout trata ``test/`` igual que ``tests/`` (Polylith guarda las pruebas en ``test/``)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TASK_ID = "task-gate"
SINGULAR = "test/components/ns/b/reglas.py"


def _run(root: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(REPO)}  # el CLI de este checkout, no el instalado
    return subprocess.run(argv, cwd=root, capture_output=True, text=True, env=env)


def _deskops(root: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    return _run(root, sys.executable, "-m", "deskops", *argv)


def _tests_receipt(root: Path, target: str, *, reference: bool, validation: str) -> str:
    """Desk temporal con una tarea task.code; devuelve el recibo de tests que escribe ``closeout verify``."""
    (root / target).parent.mkdir(parents=True)
    (root / target).write_text("REGLA = 1\n", encoding="utf-8")
    assert _run(root, "git", "init", "-q", "-b", "main").returncode == 0
    result = _deskops(root, "init", ".")
    assert result.returncode == 0, result.stdout + result.stderr
    argv = ["add", "task", "--title", "gate", "--goal", "g", "--scope", "s"]
    argv += ["--validation", validation, "--task-type", "task.code"]
    if reference:
        argv.append(json.dumps({"references": [target]}))
    result = _deskops(root, *argv)
    assert result.returncode == 0, result.stdout + result.stderr
    result = _deskops(root, "closeout", "verify", "--task", TASK_ID)
    receipt = root / "desk" / "reviews" / TASK_ID / "evidence-tests-1.md"
    assert receipt.is_file(), result.stdout + result.stderr
    return receipt.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("reference", "validation"),
    [(True, "pytest"), (False, f"pytest {SINGULAR}")],
    ids=["references", "validation"],
)
def test_un_py_bajo_test_cuenta(tmp_path: Path, reference: bool, validation: str) -> None:
    receipt = _tests_receipt(tmp_path, SINGULAR, reference=reference, validation=validation)
    assert "verdict: accepted" in receipt


@pytest.mark.parametrize(
    ("reference", "validation"),
    [(True, "pytest"), (False, "pytest contest/x.py")],
    ids=["references", "validation"],
)
def test_contest_no_cuenta(tmp_path: Path, reference: bool, validation: str) -> None:
    receipt = _tests_receipt(tmp_path, "contest/x.py", reference=reference, validation=validation)
    assert "verdict: rejected" in receipt
