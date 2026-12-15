"""deskops usa sldb solo por ``sldb.api``: ningún import de módulos internos de sldb.

El código de sldb vive en ladrillos Polylith (``components/sldb/<brick>``) que pueden
moverse; la única puerta estable es ``sldb.api``. La única excepción es la ruta
rápida del residente (``surfaces/cli/thin.py``): importar ``sldb.api`` cuesta un
segundo y el cliente del residente unos 20 ms, y esa ruta existe para arrancar en
milisegundos.
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "deskops"

#: módulo de deskops -> módulos internos de sldb que puede importar, con su motivo.
EXCEPCIONES: dict[str, set[str]] = {
    # Ruta rápida del residente: no puede pagar el import de sldb.api.
    "deskops/surfaces/cli/thin.py": {"sldb.resident", "sldb.resident.roots"},
}


def _imports_de_sldb(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            if node.module == "sldb" or node.module.startswith("sldb."):
                found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names if alias.name == "sldb" or alias.name.startswith("sldb."))
    return found


def _es_api(modulo: str) -> bool:
    # Solo la raíz: los submódulos sldb.api.<x>.<y> son rutas viejas que sldb resuelve a su
    # ladrillo mientras dura la migración, no una puerta estable.
    return modulo == "sldb.api"


def test_deskops_importa_sldb_solo_por_su_api() -> None:
    violaciones: list[str] = []
    for path in sorted(PACKAGE.rglob("*.py")):
        rel = path.relative_to(ROOT).as_posix()
        permitidos = EXCEPCIONES.get(rel, set())
        for modulo in sorted(m for m in _imports_de_sldb(path) - permitidos if not _es_api(m)):
            violaciones.append(f"{rel}: {modulo}")
    assert not violaciones, "imports internos de sldb (usa sldb.api):\n" + "\n".join(violaciones)


def test_las_excepciones_siguen_vigentes() -> None:
    """Una excepción que ya no se usa se borra, para que no quede una puerta abierta."""
    for rel, permitidos in EXCEPCIONES.items():
        assert _imports_de_sldb(ROOT / rel) & permitidos, f"{rel} ya no importa {sorted(permitidos)}: borra la excepción"
