"""Guarda: la raíz del paquete ``deskops/`` no tiene módulos fuera de las capas.

Solo pueden vivir ahí ``__init__.py``/``__main__.py`` y los paquetes de capa
(``core``, ``ops``, ``runtime``, ``operations``, ``surfaces``, ``testing``).
Un módulo suelto en la raíz o un paquete sin capa (como los viejos shims de
compatibilidad ``deskops.doc_access`` o ``deskops.cli``) hace fallar esta
guarda: el código nuevo entra por su capa. Los datos empaquetados sin Python
(``deskops/data/``) no son un módulo y no cuentan.

Única excepción: ``models/``. Es el shim ``deskops.models`` que se mantiene
solo porque los ``.sldb/store.yaml`` de los repos consumidores declaran
``model_ref deskops.models:<Doc>`` (y ``path: deskops/models/<archivo>.py``);
borrarlo los rompe a todos a la vez. Ver MIGRATE.md: cada repo migra cuando
quiere y el shim se borra cuando ningún store lo declare.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAQUETE = ROOT / "deskops"

LAYER_PACKAGES = {"core", "ops", "runtime", "operations", "surfaces", "testing"}
# Excepción única y temporaria: el shim deskops.models para los stores
# consumidores que aún declaran la forma vieja (ver MIGRATE.md).
ALLOWED_ROOT_EXCEPTIONS = {"models"}
ROOT_FILES = {"__init__.py", "__main__.py"}


def test_root_package_has_no_modules_outside_the_layers() -> None:
    offenders: list[str] = []
    for path in sorted(PAQUETE.rglob("*.py")):
        relative = path.relative_to(PAQUETE)
        if relative.parent == Path("."):
            if path.name not in ROOT_FILES:
                offenders.append(f"{relative} (módulo suelto en la raíz)")
        elif relative.parts[0] not in LAYER_PACKAGES and relative.parts[0] not in ALLOWED_ROOT_EXCEPTIONS:
            offenders.append(f"{relative} (fuera de los paquetes de capa)")
    assert not offenders, (
        "la raíz de deskops/ solo admite __init__.py/__main__.py, los paquetes de capa "
        f"{sorted(LAYER_PACKAGES)} y la excepción {sorted(ALLOWED_ROOT_EXCEPTIONS)} "
        "(ver MIGRATE.md); mover el módulo a su capa:\n" + "\n".join(offenders)
    )
