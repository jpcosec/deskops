"""Caja negra: un desk temporal por test, construido corriendo el CLI como subproceso.

El template de sesión se crea UNA vez con ``deskops init`` en subproceso (es lento: levanta
el store global y el local); cada test recibe una copia con git inicializado —usuario,
``.gitignore`` de cachés y un commit semilla— igual que lo que deja ``deskops init`` en un
repo recién creado. Ningún test importa deskops: todo va por ``[sys.executable, '-m',
'deskops']`` con cwd en el desk y HOME en un temporal (el autouse de ``tests/conftest.py``
ya apunta HOME a ``tmp_path/home``); las aserciones leen archivos, ``git log`` y
``sldb find --format json`` en subproceso.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

CLI = [sys.executable, "-m", "deskops"]
SLDB = [sys.executable, "-m", "sldb"]

FAKE_PI = """#!/usr/bin/env python3
print(
    "REFORMULACION\\n"
    "Propósito: revisar el encargo.\\n"
    "AMBIGUEDADES: ninguna.\\n"
    "DRY-RUN: leer, proponer, validar, sin ejecutar.\\n"
    "FUTURO: otro nodo o un humano."
)
"""


def _git(cwd: Path, *argv: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *argv], cwd=cwd, capture_output=True, text=True, env=env)


class Desk:
    """Un repo temporal con desk; ``run`` ejecuta deskops como subproceso ahí dentro."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def run(
        self, *argv: str, expect: int | None = 0, env_extra: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, **(env_extra or {})}
        result = subprocess.run([*CLI, *argv], cwd=self.root, capture_output=True, text=True, env=env)
        if expect is not None:
            assert result.returncode == expect, (
                f"deskops {' '.join(argv)} -> {result.returncode}\n{result.stdout}\n{result.stderr}"
            )
        return result

    def git(self, *argv: str) -> str:
        result = _git(self.root, *argv)
        assert result.returncode == 0, f"git {' '.join(argv)}\n{result.stdout}\n{result.stderr}"
        return result.stdout.strip()

    def sldb_find(self, term: str) -> list[dict]:
        result = subprocess.run(
            [
                *SLDB,
                "find",
                "--store",
                str(self.root / ".sldb"),
                "--format",
                "json",
                "--in",
                "physical",
                "--type",
                "doc",
                term,
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
            env=os.environ.copy(),
        )
        # sldb find sale con 1 cuando no hay resultados (results vacío en stdout).
        assert result.returncode in (0, 1), f"sldb find {term}\n{result.stdout}\n{result.stderr}"
        return json.loads(result.stdout)["results"]

    def find_doc(self, doc_id: str) -> dict:
        """El resultado de ``sldb find`` cuyo ``doc`` es exactamente ``doc_id``."""
        matches = [item for item in self.sldb_find(doc_id) if item.get("doc") == doc_id]
        assert matches, f"sldb find no devuelve el doc {doc_id}"
        return matches[0]

    def text(self, relative: str) -> str:
        return (self.root / relative).read_text(encoding="utf-8")

    def add_task(
        self,
        title: str,
        *,
        task_type: str = "task.external",
        references: list[str] | None = None,
    ) -> str:
        """``deskops add task`` y devuelve el id creado (slug del título)."""
        argv = [
            "add",
            "task",
            "--title",
            title,
            "--goal",
            "objetivo de aceptación",
            "--scope",
            "alcance de aceptación",
            "--validation",
            "pytest",
            "--task-type",
            task_type,
        ]
        if references:
            argv.append(json.dumps({"references": references}))
        self.run(*argv)
        return f"task-{title.lower().replace(' ', '-')}"


@pytest.fixture(scope="session")
def _desk_template(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """(repo, HOME) de un desk recién inicializado con ``deskops init`` en subproceso."""
    base = tmp_path_factory.mktemp("acceptance-template")
    home = base / "home"
    home.mkdir()
    (home / ".gitconfig").write_text("[user]\n\tname = Deskops Test\n\temail = test@example.com\n", encoding="utf-8")
    root = base / "repo"
    root.mkdir()
    env = {**os.environ, "HOME": str(home)}
    assert _git(root, "init", "-q", "-b", "main", env=env).returncode == 0
    assert _git(root, "config", "user.email", "test@example.com", env=env).returncode == 0
    assert _git(root, "config", "user.name", "Test", env=env).returncode == 0
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    result = subprocess.run([*CLI, "init", "."], cwd=root, capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stdout + result.stderr
    return root, home


@pytest.fixture
def desk(tmp_path: Path, _desk_template: tuple[Path, Path]) -> Desk:
    """Copia del template inicializada como repo git con un commit semilla."""
    template, _home = _desk_template
    root = tmp_path / "repo"
    shutil.copytree(template, root, ignore=shutil.ignore_patterns(".git", ".sldb_cache"))
    assert _git(root, "init", "-q", "-b", "main").returncode == 0
    assert _git(root, "config", "user.email", "test@example.com").returncode == 0
    assert _git(root, "config", "user.name", "Test").returncode == 0
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    (root / ".gitignore").write_text(".deskops.log\n.sldb_cache/\n.sldb/runtime/\n.sldb/core/\n", encoding="utf-8")
    d = Desk(root)
    d.git("add", "seed.txt", ".gitignore")
    d.git("commit", "-q", "-m", "seed")
    return d


@pytest.fixture
def template_home(_desk_template: tuple[Path, Path]) -> Path:
    """El HOME con el que se construyó el template (store global caliente, para init/bootstrap)."""
    return _desk_template[1]


@pytest.fixture
def fake_pi_env(tmp_path: Path) -> dict[str, str]:
    """PATH con un ``pi`` falso primero: ``review preflight|node`` corren sin modelo real."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    pi = bin_dir / "pi"
    pi.write_text(FAKE_PI, encoding="utf-8")
    pi.chmod(0o755)
    return {"PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"}
