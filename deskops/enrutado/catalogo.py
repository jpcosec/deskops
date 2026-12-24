"""Catálogo de modelos: precios y fuerza de OpenRouter, e inventario de pi."""

from __future__ import annotations

import json
import re
import subprocess
import time
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

URL_MODELOS = "https://openrouter.ai/api/v1/models"

VENDOR = {
    "anthropic": "anthropic",
    "openai-codex": "openai",
    "deepseek": "deepseek",
    "mistral": "mistralai",
    "google-gemini-cli": "google",
    "google-antigravity": "google",
    "meta": "meta",
}


class CatalogoNoDisponible(Exception):
    """No hay de dónde sacar el catálogo o el inventario."""


@dataclass(frozen=True)
class ModeloOR:
    id: str
    precio_prompt: float
    precio_completion: float
    gratis: bool
    intelligence_index: float | None
    coding_agent_index: float | None


@dataclass
class Catalogo:
    modelos: dict[str, ModeloOR]
    viejo: bool
    descargado: str


def _precio(valor: object) -> float | None:
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def _modelo(dato: dict) -> ModeloOR:
    pricing = dato.get("pricing") or {}
    prompt = _precio(pricing.get("prompt"))
    completion = _precio(pricing.get("completion"))
    indices = (dato.get("benchmarks") or {}).get("artificial_analysis") or {}
    return ModeloOR(
        id=dato["id"],
        precio_prompt=prompt or 0.0,
        precio_completion=completion or 0.0,
        gratis=dato["id"].endswith(":free") or (prompt == 0 and completion == 0),
        intelligence_index=indices.get("intelligence_index"),
        coding_agent_index=indices.get("coding_agent_index"),
    )


def _parsear(crudo: bytes) -> dict[str, ModeloOR]:
    """Lanza ValueError si `crudo` no es JSON con una lista `data`."""
    documento = json.loads(crudo)
    datos = documento.get("data") if isinstance(documento, dict) else None
    if not isinstance(datos, list):
        raise ValueError("la respuesta no tiene una lista `data`")
    modelos = (_modelo(d) for d in datos if isinstance(d, dict) and "id" in d)
    return {m.id: m for m in modelos}


def _catalogo(modelos: dict[str, ModeloOR], archivo: Path, *, viejo: bool) -> Catalogo:
    fecha = datetime.fromtimestamp(archivo.stat().st_mtime, tz=UTC)
    return Catalogo(modelos, viejo, fecha.isoformat(timespec="seconds"))


def cargar_catalogo(
    cache_dir: Path,
    *,
    max_age_h: float = 24,
    red: bool = True,
    abrir=urllib.request.urlopen,
) -> Catalogo:
    archivo = cache_dir / "openrouter-models.json"
    en_cache = None
    fresco = False
    try:
        en_cache = _parsear(archivo.read_bytes())
        fresco = time.time() - archivo.stat().st_mtime < max_age_h * 3600
    except (OSError, ValueError):
        pass  # ausente o ilegible: se trata como ausente
    if en_cache is not None and fresco:
        return _catalogo(en_cache, archivo, viejo=False)

    causa = "red desactivada"
    if red:
        try:
            crudo = abrir(URL_MODELOS, timeout=30).read()
            modelos = _parsear(crudo)
        except Exception as error:
            causa = f"{type(error).__name__}: {error}"
        else:
            cache_dir.mkdir(parents=True, exist_ok=True)
            archivo.write_bytes(crudo)
            return _catalogo(modelos, archivo, viejo=False)

    if en_cache is None:
        raise CatalogoNoDisponible(f"sin caché en {archivo} ({causa})")
    return _catalogo(en_cache, archivo, viejo=True)


def listar_pi() -> str:
    try:
        proceso = subprocess.run(
            ["pi", "--list-models"], capture_output=True, text=True, timeout=60
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise CatalogoNoDisponible(f"`pi --list-models` falló: {error}") from error
    return proceso.stdout


def inventario_pi(texto: str) -> list[tuple[str, str]]:
    filas = [linea.split() for linea in texto.splitlines() if linea.strip()]
    # El encabezado puede venir precedido de avisos de pi (ver el fixture).
    for posicion, fila in enumerate(filas):
        if fila[0] == "provider":
            del filas[posicion]
            break
    return [(fila[0], fila[1]) for fila in filas if len(fila) >= 2]


def mapear(
    provider: str,
    model: str,
    catalogo: Catalogo,
    alias: dict[str, str] | None = None,
) -> str | None:
    clave = f"{provider}/{model}"
    if alias and clave in alias:
        return alias[clave]
    if provider == "openrouter":
        candidato = model
    elif provider in VENDOR:
        candidato = f"{VENDOR[provider]}/{re.sub(r'(?<=[0-9])-(?=[0-9])', '.', model)}"
    else:
        return None
    return candidato if candidato in catalogo.modelos else None
