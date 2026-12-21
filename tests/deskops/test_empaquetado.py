"""Los datos del paquete viajan en la instalación con pip, no solo en la editable."""

from __future__ import annotations

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_todo_archivo_de_data_esta_declarado_en_package_data() -> None:
    package = ROOT / "deskops"
    patterns = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    declared = patterns["tool"]["setuptools"]["package-data"]["deskops"]
    shipped = {path for pattern in declared for path in package.glob(pattern) if path.is_file()}
    present = {p for p in (package / "data").rglob("*") if p.is_file() and p.suffix not in {".py", ".pyc"}}
    assert sorted(str(p.relative_to(package)) for p in present - shipped) == []
