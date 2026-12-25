"""``closeout commit`` se niega mientras la tarea tenga una pregunta abierta (``deskops ask``), por el CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TASK_ID = "task-con-pregunta"
URL = "https://example.com/tarea-externa"
FAKE_PI = """#!/usr/bin/env python3
print("REFORMULACION\\nAMBIGUEDADES: ninguna.\\nDRY-RUN: leer y validar.")
"""


def _desk(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    """Repo git con desk y un commit semilla; ``pi`` y ``claude`` falsos para el recibo preflight."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("pi", "claude"):
        fake = bin_dir / name
        fake.write_text(FAKE_PI, encoding="utf-8")
        fake.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "PYTHONPATH": str(REPO),  # el CLI de este checkout, no el instalado
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@t",
    }
    root = tmp_path / "proj"
    root.mkdir()
    _run(root, env, "git", "init", "-q", "-b", "main")
    _deskops(root, env, "init", ".")
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    _run(root, env, "git", "add", "seed.txt")
    _run(root, env, "git", "commit", "-q", "-m", "seed")
    return root, env


def _run(root: Path, env: dict[str, str], *argv: str, ok: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(argv, cwd=root, capture_output=True, text=True, env=env)
    if ok:
        assert result.returncode == 0, f"{' '.join(argv)}\n{result.stdout}\n{result.stderr}"
    return result


def _deskops(root: Path, env: dict[str, str], *argv: str, ok: bool = True) -> subprocess.CompletedProcess[str]:
    return _run(root, env, sys.executable, "-m", "deskops", *argv, ok=ok)


def _ready_to_close(root: Path, env: dict[str, str]) -> None:
    argv = ["add", "task", "--title", "con pregunta", "--goal", "g", "--scope", "s", "--validation", "pytest"]
    _deskops(root, env, *argv, "--task-type", "task.external", json.dumps({"references": [URL]}))
    out = _deskops(root, env, "review", "preflight", TASK_ID, "--run", "r1").stdout
    review_id = next(line.split(": ", 1)[1] for line in out.splitlines() if line.startswith("review:"))
    _deskops(root, env, "review", "dispose", review_id, "--verdict", "accepted", "--reason", "r")
    _deskops(root, env, "advance", "task", TASK_ID)
    _deskops(root, env, "advance", "task", TASK_ID)
    _deskops(root, env, "closeout", "verify", "--task", TASK_ID)


def test_una_pregunta_abierta_frena_el_cierre_hasta_que_se_responde(tmp_path: Path) -> None:
    root, env = _desk(tmp_path)
    _ready_to_close(root, env)
    asked = json.loads(_deskops(root, env, "ask", TASK_ID, "¿Cuál es el nombre?", "--format", "json").stdout)
    head = _run(root, env, "git", "rev-parse", "HEAD").stdout
    commit = ["closeout", "commit", "--task", TASK_ID, "--no-run", "--reason", "r"]

    refused = _deskops(root, env, *commit, ok=False)

    output = refused.stdout + refused.stderr
    assert refused.returncode != 0, output
    assert asked["id"] in output and "¿Cuál es el nombre?" in output
    assert f"answer {asked['id']} --text" in output
    assert _run(root, env, "git", "rev-parse", "HEAD").stdout == head
    assert (root / "desk" / "tasks" / f"{TASK_ID}.md").is_file()

    _deskops(root, env, "answer", asked["id"], "--text", "polylith")
    _deskops(root, env, *commit)

    assert _run(root, env, "git", "rev-parse", "HEAD").stdout != head
    assert not (root / "desk" / "tasks" / f"{TASK_ID}.md").exists()
