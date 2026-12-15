"""Helpers compartidos y únicos del núcleo: lectura de frontmatter vía sldb y utilidades chicas.

El frontmatter se lee solo con la API de sldb (``frontmatter_mapping`` /
``strip_frontmatter``): los textos que llegan aquí son a menudo crudos — un blob
de git, una semilla empaquetada, un documento que el modelo rechaza — y no
admiten ``extract_document_payload``, que exige un documento registrado y válido
en un store. Tampoco se parte el documento a mano en cada módulo.
"""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

import yaml
from sldb.api import frontmatter_mapping, strip_frontmatter

__all__ = [
    "_coerce_list",
    "_now",
    "_under",
    "_yaml_scalar",
    "frontmatter",
    "frontmatter_mapping",
    "markdown_body",
    "strip_frontmatter",
]


def frontmatter(text: str) -> dict[str, Any]:
    """El mapping del frontmatter de ``text`` leído por sldb; ``{}`` cuando no hay o no es un mapping.

    Devuelve una copia profunda: el mapping de sldb se comparte cacheado, y un
    llamante que edite una lista anidada no puede cambiar lo que leen los demás.
    """
    mapping = frontmatter_mapping(text)
    return copy.deepcopy(mapping) if mapping is not None else {}


def markdown_body(text: str) -> str:
    """``text`` sin el bloque de frontmatter inicial, leído por sldb (sin cambios cuando no hay)."""
    if frontmatter_mapping(text) is None:
        return text
    return strip_frontmatter(text)


def _yaml_scalar(value: Any) -> str:
    """YAML de una línea para un escalar o una colección: JSON es un subconjunto de YAML y nunca envuelve.

    Un string va plano solo cuando YAML lo lee de vuelta como el mismo string; si no,
    entrecomillado simple. Los no-string (número, bool, lista) van en JSON, que YAML lee igual.
    """
    if isinstance(value, str):
        try:
            # Legítimo: la prueba de si un escalar es YAML plano no lee ningún documento ni store.
            if "\n" not in value and yaml.safe_load(f"k: {value}") == {"k": value}:
                return value
        except yaml.YAMLError:
            pass
        return "'" + value.replace("\n", " ").replace("'", "''") + "'"
    return json.dumps(value, ensure_ascii=False)


def _coerce_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    if value in (None, ""):
        return []
    return [str(value)]


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _under(path: Path, base: Path) -> PurePosixPath | None:
    """``path`` relativo a ``base`` cuando está bajo ``base``; ``None`` en caso contrario."""
    for candidate in (base, base.resolve()):
        try:
            return PurePosixPath(path.relative_to(candidate).as_posix())
        except ValueError:
            continue
    return None
