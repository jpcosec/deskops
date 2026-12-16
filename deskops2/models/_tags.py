"""One tag vocabulary: a document's ``tags`` never repeat its model's own semantic tags."""

from __future__ import annotations

import re
from collections.abc import Iterable

from sldb.api import model_semantic_tags

_CLASS_NAME = re.compile(r"^[A-Z][A-Za-z0-9]*Doc$")


def _norm(value: str) -> str:
    return value.replace("-", "_")


def _restates(tag: str, model_tags: list[str]) -> bool:
    namespace, colon, value = tag.partition(":")
    if not colon or not namespace or not value:
        return False
    if namespace == "artifact":
        return any(t.startswith("type.") and _norm(t.rsplit(".", 1)[-1]) == _norm(value) for t in model_tags)
    if namespace in ("workspace", "layer", "type"):
        dotted = f"{namespace}.{value}"
        return any(t == dotted or t.startswith(dotted + ".") for t in model_tags)
    return False


def canonical_tags(tags: Iterable[str], model: type | None) -> list[str]:
    """``tags`` without repeats, class names or restatements of the model's own tags, in order."""
    model_tags = model_semantic_tags(model) if model is not None else []
    kept: list[str] = []
    for tag in tags:
        if not isinstance(tag, str):
            kept.append(tag)
            continue
        if tag in kept or _CLASS_NAME.match(tag) or _restates(tag, model_tags):
            continue
        kept.append(tag)
    return kept
