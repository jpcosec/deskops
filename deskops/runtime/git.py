"""El único corredor de git del runtime: ``_git`` devuelve el proceso; ``git_text`` el stdout limpio."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


def _git(
    root: Path, *argv: str, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Corre ``git`` en ``root`` sin tocar stdin y devuelve el proceso completo.

    Los mensajes se parsean (p. ej. «would be overwritten»), así que git no debe
    localizarlos ni entrecomillar rutas; con ``env`` dado, ese es el entorno entero.
    """
    if env is None:
        env = {**os.environ, "LC_ALL": "C", "LANGUAGE": ""}
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *argv],
        cwd=root,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        env=env,
    )


def git_text(root: Path, *argv: str, env: dict[str, str] | None = None) -> str:
    """El stdout de ``git`` sin espacios extremos; ``RuntimeError`` con el detalle si git falla."""
    result = _git(root, *argv, env=env)
    if result.returncode != 0:
        detail = " ".join((result.stderr.strip() or result.stdout.strip() or f"codigo {result.returncode}").split())
        raise RuntimeError(f"git {' '.join(argv)}: {detail}")
    return result.stdout.strip()
