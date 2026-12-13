"""El núcleo se prueba sin subprocesos: ban autouse durante la llamada del test.

La convención completa está en ``tests/README.md``. El ban se aplica en la fase
de *llamada* (``pytest_runtest_call``) y no en la de setup: las fixtures de
``tests/conftest.py`` (``desk``, ``lifecycle_desk``) preparan repos y stores con
git en el setup, y eso es infraestructura del test, no el código bajo prueba.

Excepción explícita: un módulo puede marcarse ``allow_subprocess`` cuando el
escenario ejercita un cierre que exige commits git reales (hoy
``test_escenarios.py``, W3/W5). Los tests nuevos del núcleo no se marcan: si el
código bajo prueba spawnea un subproceso, el test falla.
"""

from __future__ import annotations

import subprocess

import pytest


def _subprocess_forbidden(*args: object, **kwargs: object) -> None:
    raise AssertionError(
        "subprocess está prohibido en los tests del núcleo (tests/core): "
        "el código bajo prueba debe correr en proceso, sin subprocesos"
    )


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "allow_subprocess: el escenario necesita subprocesos reales (p. ej. commits git "
        "de un cierre); exime del ban autouse de tests/core. Los tests nuevos no se marcan.",
    )


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item: pytest.Item):
    if item.get_closest_marker("allow_subprocess") is not None:
        return (yield)
    originals = (subprocess.run, subprocess.Popen, subprocess.check_output)
    subprocess.run = _subprocess_forbidden  # type: ignore[misc]
    subprocess.Popen = _subprocess_forbidden  # type: ignore[misc,mypy-asset-type]
    subprocess.check_output = _subprocess_forbidden  # type: ignore[misc]
    try:
        return (yield)
    finally:
        subprocess.run, subprocess.Popen, subprocess.check_output = originals
