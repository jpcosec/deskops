"""One tag vocabulary: a document's ``tags`` never repeat its model's own semantic tags."""

from __future__ import annotations

import re
from collections.abc import Iterable

from sldb.api import model_semantic_tags

_CLASS_NAME = re.compile(r"^[A-Z][A-Za-z0-9]*Doc$")
_NAMESPACE_PATTERN = re.compile(r"^[a-z][a-z0-9_-]*$")
_EXAMPLE_PATTERN = re.compile(r"(?P<namespace>[a-z][a-z0-9_-]*):[a-z0-9][a-z0-9_.-]*$")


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


def check_tag_namespace(name: str, examples: list[str]) -> str:
    """A declared atom tag namespace: a lowercase slug, with examples using it.

    Raises ``ValueError`` with the refusal text; the operation lets it through,
    so the CLI reports it exactly as a domain error.
    """
    if not _NAMESPACE_PATTERN.fullmatch(name):
        raise ValueError("Namespace must match ^[a-z][a-z0-9_-]*$.")
    for item in examples:
        match = _EXAMPLE_PATTERN.fullmatch(item)
        if match is None or match.group("namespace") != name:
            raise ValueError(f"Example '{item}' must use namespace '{name}'.")
    return name


DERIVED_REASON = "derived from the model's own tags"


def dropped_tags(tags: Iterable[str], model: type | None) -> list[dict[str, str]]:
    """The requested ``tags`` that :func:`canonical_tags` would not keep, each with its reason."""
    requested = list(tags)
    remaining = canonical_tags(requested, model)
    model_tags = model_semantic_tags(model) if model is not None else []
    dropped: list[dict[str, str]] = []
    for tag in requested:
        if tag in remaining:
            remaining.remove(tag)
            continue
        if isinstance(tag, str) and _CLASS_NAME.match(tag):
            reason = "the name of a model class"
        elif isinstance(tag, str) and _restates(tag, model_tags):
            reason = DERIVED_REASON
        else:
            reason = "repeated"
        dropped.append({"tag": str(tag), "reason": reason})
    return dropped
