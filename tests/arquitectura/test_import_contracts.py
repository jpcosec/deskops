"""Los contratos de capas de ``pyproject.toml`` (``[tool.importlinter]``) se cumplen.

``lint-imports`` (dev dependency ``import-linter``) verifica los cuatro contratos
de la tarea de capas: core no importa ops/runtime/operations/surfaces ni
``subprocess``; runtime no importa ops/operations/surfaces; ops no importa
operations/surfaces; y surfaces importa solo ``operations`` más los tipos/datos de
core que su contrato allowlistea (``models.*``, ``errors``, ``config``, ``paths``,
``about``, ``project_identity``, ``doc_readability``).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_lint_imports_pasa() -> None:
    lint_imports = shutil.which("lint-imports") or str(Path(sys.executable).with_name("lint-imports"))
    if not Path(lint_imports).exists():
        pytest.skip("import-linter no instalado (extra dev: pip install -e '.[dev]')")
    done = subprocess.run(
        [lint_imports, "--no-cache"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr
