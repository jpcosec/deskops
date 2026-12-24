"""Juicio de Jev sobre la dificultad y el tipo de una tarea."""

from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

URL = "https://api.typesafe.ai/v1/systemone"
MODELO = "jev-latest"

CRITERIOS_DIFICULTAD = [
    "Trivial: un cambio mecánico en uno o dos archivos, sin decisiones",
    "Rutinaria: cambio localizado que sigue patrones existentes del repo",
    "Difícil: varios módulos, un contrato o comando nuevo, o decisiones de diseño",
    "Muy difícil: modelo de datos compartido, migración, varios repos o mucha ambigüedad",
]

CRITERIOS_TIPO = {
    "implementar": "agrega comportamiento nuevo",
    "corregir": "arregla un defecto de comportamiento existente",
    "refactorizar": "reordena código sin cambiar el comportamiento",
    "documentar": "solo documentos o texto",
    "investigar": "averiguar o medir sin cambiar el producto",
    "configurar": "cambia configuración, dependencias o entorno",
}


class _RespuestaInvalida(ValueError):
    """La respuesta llegó, pero no trae una dificultad utilizable."""


@dataclass
class Juicio:
    dificultad: int
    dificultad_score: float | None
    confianza: float | None
    tipo: str | None
    probabilidades: dict
    fuente: str
    motivo: str
    modelo_jev: str | None


def estado_de_tarea(task: dict) -> dict:
    textos = ("title", "goal", "scope", "implementation_path", "done_when", "task_type")
    estado = {campo: task.get(campo) or "" for campo in textos}
    estado["files"] = task.get("files") or []
    return estado


def cuerpo(task: dict) -> dict:
    return {
        "model": MODELO,
        "state": estado_de_tarea(task),
        "questions": {
            "dificultad": {
                "type": "score",
                "instructions": "¿Qué tan difícil es esta tarea de software para un agente de código?",
                "criteria": CRITERIOS_DIFICULTAD,
            },
            "tipo": {
                "type": "choice",
                "instructions": "¿Qué se pide en esta tarea?",
                "criteria": CRITERIOS_TIPO,
            },
        },
    }


def _clave_cache(task: dict) -> str:
    contenido = {
        "modelo": MODELO,
        "state": estado_de_tarea(task),
        "criterios": [CRITERIOS_DIFICULTAD, CRITERIOS_TIPO],
    }
    texto = json.dumps(contenido, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(texto.encode()).hexdigest()


def _key_de_secrets() -> str | None:
    try:
        texto = (Path.home() / ".pi" / "agent" / "secrets.env").read_text(encoding="utf-8")
    except (OSError, UnicodeError, RuntimeError):
        return None
    key = None
    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        nombre, igual, valor = linea.removeprefix("export ").partition("=")
        if igual and nombre.strip() == "TYPESAFE_API_KEY":
            valor = valor.strip()
            if valor[:1] in ('"', "'") and (len(valor) < 2 or valor[-1] != valor[0]):
                continue  # comilla sin cierre: línea mal formada
            key = valor.strip("\"'").strip()
    return key or None


def _enviar_http(datos: dict, key: str) -> dict:
    pedido = urllib.request.Request(
        URL,
        data=json.dumps(datos).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(pedido, timeout=20) as respuesta:
        return json.load(respuesta)


def _orden_de_clave(clave: str) -> tuple[float, str]:
    try:
        return float(clave), clave
    except ValueError:
        return float("inf"), clave


def _interpretar(respuesta: dict) -> Juicio:
    """Convierte una respuesta cruda; lanza ValueError si no sirve."""
    try:
        answers = respuesta["answers"]
        dificultad = answers["dificultad"]
    except (KeyError, TypeError):
        raise _RespuestaInvalida("respuesta sin answers.dificultad") from None
    invalida = _RespuestaInvalida("respuesta sin dificultad utilizable")
    try:
        probabilidades = dificultad.get("probabilities") or {}
        score = dificultad.get("score")
    except AttributeError:
        raise invalida from None

    nivel = None
    if probabilidades and max(probabilidades.values()) > 0:
        maximo = max(probabilidades.values())
        claves = [k for k, p in probabilidades.items() if p == maximo]
        ganadora = min(claves, key=_orden_de_clave)
        if ganadora in ("0", "1", "2", "3"):
            nivel = int(ganadora)
    if nivel is None:
        if score is None:
            raise invalida
        nivel = min(max(round(score), 0), 3)

    tipo = answers.get("tipo") or {}
    return Juicio(
        dificultad=nivel,
        dificultad_score=score,
        confianza=dificultad.get("confidence"),
        tipo=tipo.get("choice"),
        probabilidades={
            "dificultad": probabilidades,
            "tipo": tipo.get("probabilities") or {},
        },
        fuente="jev",
        motivo="juicio de Jev",
        modelo_jev=respuesta.get("model"),
    )


def _sin_jev(dificultad: int, motivo: str) -> Juicio:
    return Juicio(
        dificultad=dificultad,
        dificultad_score=None,
        confianza=None,
        tipo=None,
        probabilidades={},
        fuente="sin-jev",
        motivo=motivo,
        modelo_jev=None,
    )


def _motivo_de_error(error: Exception, key: str) -> str:
    return f"{type(error).__name__}: {str(error).replace(key, '***')}"


def juzgar_tarea(
    task: dict,
    *,
    cache_dir: Path,
    dificultad_por_defecto: int = 2,
    enviar: Callable[[dict], dict] | None = None,
    key: str | None = None,
) -> Juicio:
    archivo = Path(cache_dir) / "jev" / f"{_clave_cache(task)}.json"
    try:
        return _interpretar(json.loads(archivo.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, AttributeError):
        pass  # sin caché o caché corrupto: se envía

    key = key or os.environ.get("TYPESAFE_API_KEY") or _key_de_secrets()
    if not key:
        return _sin_jev(dificultad_por_defecto, "sin TYPESAFE_API_KEY")

    try:
        datos = cuerpo(task)
        respuesta = enviar(datos) if enviar else _enviar_http(datos, key)
    except Exception as error:
        return _sin_jev(dificultad_por_defecto, _motivo_de_error(error, key))

    try:
        juicio = _interpretar(respuesta)
    except _RespuestaInvalida as error:
        return _sin_jev(dificultad_por_defecto, str(error))
    except Exception as error:
        return _sin_jev(dificultad_por_defecto, _motivo_de_error(error, key))

    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_text(json.dumps(respuesta, ensure_ascii=False), encoding="utf-8")
    return juicio
