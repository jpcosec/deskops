import json
import os
from pathlib import Path

import pytest

from deskops.enrutado.juicio import (
    CRITERIOS_DIFICULTAD,
    CRITERIOS_TIPO,
    cuerpo,
    juzgar_tarea,
)

FIXTURE = Path(__file__).parent.parent / "fixtures" / "enrutado" / "jev-response.json"
TAREA = {
    "title": "Corregir un typo en README.md",
    "goal": "Arreglar el typo",
    "files": ["README.md"],
    "task_type": "task.docs",
}


def respuesta() -> dict:
    datos = json.loads(FIXTURE.read_text(encoding="utf-8"))
    datos["answers"]["dificultad"] = datos["answers"].pop("difficulty")
    datos["answers"]["tipo"] = datos["answers"].pop("kind")
    return datos


def no_enviar(_):
    raise AssertionError("no debía enviar")


@pytest.fixture
def sin_key(monkeypatch, tmp_path):
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path


def test_cuerpo():
    datos = cuerpo({**TAREA, "id": "no-viaja"})
    assert datos["model"] == "jev-latest"
    assert set(datos["state"]) == {
        "title",
        "goal",
        "scope",
        "implementation_path",
        "files",
        "done_when",
        "task_type",
    }
    assert datos["state"]["scope"] == ""
    assert datos["questions"]["dificultad"]["type"] == "score"
    assert datos["questions"]["dificultad"]["criteria"] == CRITERIOS_DIFICULTAD
    assert [c.split(":")[0] for c in CRITERIOS_DIFICULTAD] == [
        "Trivial",
        "Rutinaria",
        "Difícil",
        "Muy difícil",
    ]
    assert datos["questions"]["tipo"]["type"] == "choice"
    assert datos["questions"]["tipo"]["criteria"] == CRITERIOS_TIPO


def test_juicio_y_cache(tmp_path):
    datos = respuesta()
    juicio = juzgar_tarea(TAREA, cache_dir=tmp_path, key="x", enviar=lambda _: datos)
    assert juicio.fuente == "jev"
    assert juicio.dificultad == 0
    assert juicio.modelo_jev == "jev-1.14.0"
    assert juicio.tipo == datos["answers"]["tipo"]["choice"]
    assert juzgar_tarea(TAREA, cache_dir=tmp_path, key="x", enviar=no_enviar) == juicio


def test_cache_corrupto_se_reenvia(tmp_path):
    juzgar_tarea(TAREA, cache_dir=tmp_path, key="x", enviar=lambda _: respuesta())
    (archivo,) = (tmp_path / "jev").iterdir()
    archivo.write_text("{roto")
    juicio = juzgar_tarea(TAREA, cache_dir=tmp_path, key="x", enviar=lambda _: respuesta())
    assert juicio.fuente == "jev"
    assert json.loads(archivo.read_text()) == respuesta()


def test_sin_key(sin_key):
    juicio = juzgar_tarea(TAREA, cache_dir=sin_key, key=None, enviar=no_enviar)
    assert juicio.fuente == "sin-jev"
    assert juicio.dificultad == 2
    assert "TYPESAFE_API_KEY" in juicio.motivo
    assert juicio.tipo is None
    assert juicio.probabilidades == {}


def test_key_de_secrets_env(sin_key):
    secretos = sin_key / ".pi" / "agent" / "secrets.env"
    secretos.parent.mkdir(parents=True)
    secretos.write_text("# c\nTYPESAFE_API_KEY=a\nexport TYPESAFE_API_KEY='b'\n")
    juicio = juzgar_tarea(TAREA, cache_dir=sin_key, enviar=lambda _: respuesta())
    assert juicio.fuente == "jev"


def test_error_de_envio(tmp_path):
    def falla(_):
        raise TimeoutError("lento")

    juicio = juzgar_tarea(TAREA, cache_dir=tmp_path, key="x", enviar=falla)
    assert juicio.fuente == "sin-jev"
    assert juicio.dificultad == 2
    assert "TimeoutError" in juicio.motivo
    assert not (tmp_path / "jev").exists()


def test_respuesta_invalida_no_se_cachea(tmp_path):
    juicio = juzgar_tarea(
        TAREA, cache_dir=tmp_path, key="x", enviar=lambda _: {"answers": {"dificultad": {}}}
    )
    assert juicio.fuente == "sin-jev"
    assert juicio.motivo == "respuesta sin dificultad utilizable"
    assert not (tmp_path / "jev").exists()


@pytest.mark.skipif(not os.environ.get("TYPESAFE_API_KEY"), reason="sin TYPESAFE_API_KEY")
def test_jev_real(tmp_path):
    juicio = juzgar_tarea(TAREA, cache_dir=tmp_path)
    assert juicio.fuente == "jev", juicio.motivo
    assert 0 <= juicio.dificultad <= 3
    assert juicio.tipo in CRITERIOS_TIPO
