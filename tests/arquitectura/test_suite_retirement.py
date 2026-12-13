"""El retiro de la suite vieja avanza sin que la suite nueva dependa de ella.

Dos guardas sobre ``tests/RETIRO.md`` (el inventario de la tarea «La suite vieja se
retira a medida que cada módulo se muda a su capa»):

- Ningún test de la suite nueva (``core``/``ops``/``runtime``/``operations``/
  ``surfaces``/``acceptance``/``arquitectura``) importa un módulo ``test_*`` de la
  raíz de ``tests/``: mientras ``tests/core`` importaba helpers de
  ``tests/test_closeout_evidence_receipts.py``, ese archivo viejo no se podía
  retirar; los helpers compartidos viven en módulos de
  soporte (``tests/closeout_desk.py``, ``tests/activation_receipts.py``).
- El inventario y el directorio coinciden exactamente: agregar un ``tests/test_*.py``
  sin fila, o retirar uno sin borrarla, rompe la suite. Cada fila nombra su veredicto
  y su condición de retiro.
"""

from __future__ import annotations

import re
from pathlib import Path

TESTS = Path(__file__).resolve().parents[1]
NEW_SUITE_DIRS = ("core", "ops", "runtime", "operations", "surfaces", "acceptance", "arquitectura")
VERDICTS = ("mantener", "candidato", "implementacion", "soporte")
OLD_IMPORT = re.compile(r"^\s*(?:from|import)\s+(test_\w+)\b", re.MULTILINE)
INVENTORY_ROW = re.compile(r"^\| `(tests/test_\w+\.py)` \|", re.MULTILINE)


def test_new_suite_does_not_import_from_the_old_suite() -> None:
    offenders = []
    for dirname in NEW_SUITE_DIRS:
        for path in sorted((TESTS / dirname).glob("*.py")):
            for module in OLD_IMPORT.findall(path.read_text(encoding="utf-8")):
                offenders.append(f"{path.relative_to(TESTS)} imports {module}")
    assert not offenders, (
        "la suite nueva importa de la suite vieja; mover el helper a un módulo de "
        "soporte en tests/ (closeout_desk.py, activation_receipts.py):\n" + "\n".join(offenders)
    )


def test_retirement_inventory_covers_every_old_file() -> None:
    inventory = TESTS / "RETIRO.md"
    assert inventory.is_file(), "falta tests/RETIRO.md: el inventario del retiro de la suite vieja"
    listed = set(INVENTORY_ROW.findall(inventory.read_text(encoding="utf-8")))
    on_disk = {f"tests/{path.name}" for path in TESTS.glob("test_*.py")}
    assert listed == on_disk, (
        f"tests/RETIRO.md desincronizado: sin fila {sorted(on_disk - listed)}, sin archivo {sorted(listed - on_disk)}"
    )
    for line in inventory.read_text(encoding="utf-8").splitlines():
        if INVENTORY_ROW.match(line):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            assert len(cells) == 5, line
            assert cells[3].split(" ")[0] in VERDICTS, line
            assert cells[4], line
