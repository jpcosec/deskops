import io
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

from deskops.enrutado.catalogo import (
    URL_MODELOS,
    CatalogoNoDisponible,
    cargar_catalogo,
    inventario_pi,
    mapear,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "enrutado"
CRUDO = (FIXTURES / "openrouter-models.json").read_bytes()
DATOS = json.loads(CRUDO)["data"]
TEXTO_PI = (FIXTURES / "pi-list-models.txt").read_text()


def abrir_fixture(url, timeout):
    assert (url, timeout) == (URL_MODELOS, 30)
    return io.BytesIO(CRUDO)


def abrir_sin_red(url, timeout):
    raise OSError("sin red")


def no_llamar(url, timeout):
    pytest.fail("no debía usar la red")


def envejecer(archivo):
    antes = time.time() - 48 * 3600
    os.utime(archivo, (antes, antes))


@pytest.fixture
def cat(tmp_path):
    return cargar_catalogo(tmp_path, abrir=abrir_fixture)


def test_carga_desde_red(tmp_path):
    cat = cargar_catalogo(tmp_path / "nuevo", abrir=abrir_fixture)
    assert len(cat.modelos) == len(DATOS)
    assert cat.modelos["anthropic/claude-sonnet-5.6"].coding_agent_index == 57
    assert all(m.gratis for m in cat.modelos.values() if m.id.endswith(":free"))
    assert not cat.viejo
    assert datetime.fromisoformat(cat.descargado).tzinfo == UTC
    assert (tmp_path / "nuevo" / "openrouter-models.json").read_bytes() == CRUDO


def test_cache_fresco_y_sin_red(tmp_path, cat):
    assert not cargar_catalogo(tmp_path, abrir=no_llamar).viejo
    envejecer(tmp_path / "openrouter-models.json")
    assert cargar_catalogo(tmp_path, red=False, abrir=no_llamar).viejo
    assert cargar_catalogo(tmp_path, abrir=abrir_sin_red).viejo


@pytest.mark.parametrize("respuesta", [b"<html>", b'{"data": 1}', b"[]"])
def test_respuesta_invalida_no_pisa_el_cache(tmp_path, cat, respuesta):
    archivo = tmp_path / "openrouter-models.json"
    envejecer(archivo)
    nuevo = cargar_catalogo(tmp_path, abrir=lambda url, timeout: io.BytesIO(respuesta))
    assert nuevo.viejo
    assert archivo.read_bytes() == CRUDO


@pytest.mark.parametrize("cache", [None, b"roto"])
def test_sin_cache_ni_red(tmp_path, cache):
    if cache is not None:
        (tmp_path / "openrouter-models.json").write_bytes(cache)
    with pytest.raises(CatalogoNoDisponible, match="sin red"):
        cargar_catalogo(tmp_path, abrir=abrir_sin_red)


def test_precios_y_gratis(tmp_path):
    datos = [
        {"id": "a/cero", "pricing": {"prompt": "0", "completion": "0"}},
        {"id": "a/sin-precio"},
        {"id": "a/no-numerico", "pricing": {"prompt": "x", "completion": "0"}},
    ]
    crudo = json.dumps({"data": datos}).encode()
    modelos = cargar_catalogo(tmp_path, abrir=lambda u, timeout: io.BytesIO(crudo)).modelos
    assert [m.gratis for m in modelos.values()] == [True, False, False]
    assert all(m.precio_prompt == m.precio_completion == 0.0 for m in modelos.values())
    assert all(m.coding_agent_index is None for m in modelos.values())


def test_inventario_pi():
    pares = inventario_pi(TEXTO_PI)
    assert ("anthropic", "claude-opus-5-6") in pares
    assert len(pares) == len([x for x in TEXTO_PI.splitlines() if x.strip()]) - 1


def test_inventario_pi_sin_encabezado():
    assert all(provider != "provider" for provider, _ in inventario_pi(TEXTO_PI))


def test_mapear(cat):
    assert mapear("anthropic", "claude-sonnet-5-6", cat) == "anthropic/claude-sonnet-5.6"
    assert mapear("deepseek", "deepseek-flash", cat) is None
    destino = "deepseek/deepseek-v4.1-flash-1214"
    alias = {"deepseek/deepseek-flash": destino}
    assert mapear("deepseek", "deepseek-flash", cat, alias=alias) == destino
    assert mapear("openrouter", "z-ai/glm-5.3:free", cat) == "z-ai/glm-5.3:free"
    assert mapear("local", "qwen36", cat) is None
