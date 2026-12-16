"""Suite de aceptación independiente de la implementación (R1).

Caja negra: cada test habla con el CLI como proceso (``python -m deskops`` o
``python -m deskops2`` según ``DESKOPS_IMPL``), mira archivos del desk, la salida y git.
Ningún test importa el paquete bajo prueba.

El template de sesión se crea UNA vez corriendo ``<impl> init`` en subproceso (es lento:
levanta el store global y el local); cada test recibe una copia con git inicializado —usuario,
``.gitignore`` de cachés y un commit semilla—, igual que lo que deja ``init`` en un repo
recién creado. HOME va siempre a un directorio temporal: la suite no toca ``~/.sldb``.

Con ``DESKOPS_IMPL=nuevo`` y sin CLI de ``deskops2`` (``deskops2/__main__.py``), la suite entera se salta
con un motivo claro, sin fallar: todavía no hay implementación nueva que probar.

Este conftest anula los fixtures autouse homónimos de ``tests/conftest.py``
(``_isolated_home`` y ``_clear_global_caches``): aquelllos importan ``deskops`` en proceso,
y esta suite solo lo alcanza como subproceso.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

IMPL = os.environ.get("DESKOPS_IMPL", "viejo")
if IMPL not in ("viejo", "nuevo"):
    raise pytest.UsageError(f"DESKOPS_IMPL={IMPL!r} no vale: usá 'viejo' o 'nuevo'")

MODULE = "deskops" if IMPL == "viejo" else "deskops2"
CLI = [sys.executable, "-m", MODULE]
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


def _impl_missing() -> bool:
    return IMPL == "nuevo" and importlib.util.find_spec("deskops2.__main__") is None


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if _impl_missing():
        marker = pytest.mark.skip(
            reason="DESKOPS_IMPL=nuevo: deskops2 todavía no tiene CLI (llega en R3); la suite se salta entera"
        )
        for item in items:
            item.add_marker(marker)


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """HOME desechable por test (anula el homónimo de tests/conftest.py, que no se usa acá).

    Los subprocesos del CLI heredan este entorno, así que el store global se construye
    bajo el HOME temporal y nunca se toca el ``~/.sldb`` real.
    """
    home = tmp_path / "home"
    home.mkdir()
    (home / ".gitconfig").write_text(
        "[user]\n\tname = Deskops Test\n\temail = test@example.com\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("HOME", str(home))
    return home


@pytest.fixture(autouse=True)
def _clear_global_caches():
    """Sin caché de proceso que limpiar: todo corre en subprocesos (anula el homónimo padre)."""
    yield


def _git(cwd: Path, *argv: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *argv], cwd=cwd, capture_output=True, text=True, env=env)


class Desk:
    """Un repo temporal con desk; ``run`` ejecuta el CLI elegido como subproceso ahí dentro."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def run(
        self, *argv: str, expect: int | None = 0, env_extra: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, **(env_extra or {})}
        result = subprocess.run([*CLI, *argv], cwd=self.root, capture_output=True, text=True, env=env)
        if expect is not None:
            assert result.returncode == expect, (
                f"{MODULE} {' '.join(argv)} -> {result.returncode}\n{result.stdout}\n{result.stderr}"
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
        """``<impl> add task`` y devuelve el id creado (slug del título)."""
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
    """(repo, HOME) de un desk recién inicializado con ``<impl> init`` en subproceso."""
    base = tmp_path_factory.mktemp("aceptacion-template")
    home = base / "home"
    home.mkdir()
    (home / ".gitconfig").write_text(
        "[user]\n\tname = Deskops Test\n\temail = test@example.com\n",
        encoding="utf-8",
    )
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
