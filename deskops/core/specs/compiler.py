"""Compile raw task/artifact payloads into normalized payloads, with defaults from the models."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from typing import Any

from pydantic.fields import PydanticUndefined

from deskops.core.models.task import TaskDoc
from deskops.core.models.task_types import declared_evidence_list
from deskops.core.slugs import ascii_slug
from deskops.core.util import _coerce_list


@dataclass(slots=True)
class CompiledTaskSpec:
    task_payload: dict[str, Any]


@dataclass(slots=True)
class CompiledArtifactSpec:
    artifact_payload: dict[str, Any]


def _text(raw: dict[str, Any], key: str, fallback: Any = "") -> str:
    return str(raw.get(key) or fallback)


def _list_field(raw: dict[str, Any], key: str, fallback: Any = None) -> list[Any]:
    return _coerce_list(raw.get(key) or fallback or [])


def compile_task_spec(
    raw_payload: dict[str, Any],
    *,
    entry_node: str,
) -> CompiledTaskSpec:
    """Compile a task payload. The task starts at ``entry_node`` of the lifecycle graph
    (deskops/lifecycle.py); no per-task primitives or routine are generated.

    This is the one normalization of a task payload: a missing ``title`` is a ``KeyError``
    (the raw payload has no such key; a blank title is the model's own refusal, ``TaskDoc``),
    every list field is coerced to a list of strings, and
    ``closeout_evidence`` is stripped of blanks. ``current_node`` keeps the payload's value
    and falls back to ``entry_node`` (pass ``""`` to normalize a stored task as it is).
    """
    artifact = getattr(TaskDoc, "__artifact__", {})
    if raw_payload.get("title") is None:
        raise KeyError("Task payload must include 'title'")
    title = str(raw_payload["title"]).strip()
    slug = _slugify(title)
    task_id = str(raw_payload.get("id") or str(artifact.get("id_pattern", "task-{slug}")).format(slug=slug))
    task_payload = {
        "title": title,
        "id": task_id,
        "status": _text(raw_payload, "status", artifact.get("status_default") or "draft"),
        "why": _text(raw_payload, "why", "Not provided."),
        "goal": _text(raw_payload, "goal"),
        "scope": _text(raw_payload, "scope"),
        "references": _list_field(raw_payload, "references"),
        "depends_on": _list_field(raw_payload, "depends_on"),
        "pills": _list_field(raw_payload, "pills"),
        "files": _list_field(raw_payload, "files"),
        "pointers": _list_field(raw_payload, "pointers"),
        "implementation_path": _text(raw_payload, "implementation_path"),
        "validation": _list_field(raw_payload, "validation"),
        "done_when": _text(raw_payload, "done_when"),
        "history": _list_field(raw_payload, "history"),
        "tags": _list_field(raw_payload, "tags", list(artifact.get("tags") or [])),
        "task_type": _text(raw_payload, "task_type"),
        "inherits_from": _list_field(raw_payload, "inherits_from"),
        "inherit_acceptance_context": bool(raw_payload.get("inherit_acceptance_context") or False),
        "atoms": _list_field(raw_payload, "atoms"),
        "from_drawer": _text(raw_payload, "from_drawer"),
        "phase": _text(raw_payload, "phase"),
        "closeout_evidence": declared_evidence_list(raw_payload.get("closeout_evidence")),
    }
    task_payload["current_node"] = str(raw_payload.get("current_node") or entry_node)
    return CompiledTaskSpec(task_payload=task_payload)


def compile_artifact_spec(
    artifact_id: str,
    raw_payload: dict[str, Any],
    *,
    model_fields: Collection[str] | None = None,
    model: type | None = None,
) -> CompiledArtifactSpec:
    """Compile a raw payload into an artifact payload using the Pydantic model.

    The Pydantic model is the single source of truth for which fields exist and
    their defaults. Its ``__artifact__`` attribute carries the artifact-level
    config: id_pattern, status_default and the default tags.
    """
    from deskops.core.doc_access import ARTIFACT_MODELS

    title = _artifact_title(artifact_id, raw_payload)
    slug = _slugify(title)
    id_pattern = artifact_id_pattern(artifact_id)
    doc_id = str(raw_payload.get("id") or id_pattern.format(slug=slug))
    supported = set(model_fields or [])
    payload: dict[str, Any] = {"id": doc_id}
    if "title" in supported:
        payload["title"] = title
    model = model or ARTIFACT_MODELS.get(artifact_id)
    if model is not None:
        _apply_model_defaults(payload, raw_payload, model)
    _apply_status_default(payload, supported, artifact_id)
    _apply_tags_default(payload, supported, artifact_id, model)
    return CompiledArtifactSpec(artifact_payload=payload)


def _artifact_title(artifact_id: str, raw_payload: dict[str, Any]) -> str:
    display_value = raw_payload.get("title") or raw_payload.get("name") or raw_payload.get("id")
    if display_value is None:
        raise KeyError(f"Payload for {artifact_id} must include 'title', 'name', or 'id'")
    title = str(display_value).strip()
    if not title:
        raise ValueError(f"Payload for {artifact_id} has empty title/name/id after stripping whitespace")
    return title


def _apply_model_defaults(payload: dict[str, Any], raw_payload: dict[str, Any], model: type) -> None:
    for field_name, field_info in model.model_fields.items():
        if field_name == "id":
            continue  # already handled
        if field_name in raw_payload and raw_payload[field_name] is not None:
            payload[field_name] = raw_payload[field_name]
            continue
        _apply_field_default(payload, field_name, field_info)


def _apply_field_default(payload: dict[str, Any], field_name: str, field_info: Any) -> None:
    # Apply defaults from the Pydantic model; other default types are left for model validation.
    default = field_info.default
    if default is PydanticUndefined:
        if getattr(field_info, "default_factory", None) is not None:
            payload[field_name] = []  # default_factory=list
    elif isinstance(default, str):
        payload[field_name] = default
    elif isinstance(default, (list, tuple)):
        payload[field_name] = list(default)


def _apply_status_default(payload: dict[str, Any], supported: set[str], artifact_id: str) -> None:
    # Handle status_default from the artifact config (not in the model); an artifact
    # that declares none (atom, materialization) keeps the historical "active".
    if "status" in supported and "status" not in payload:
        status_default = artifact_status_default(artifact_id)
        payload["status"] = "active" if status_default is None else str(status_default)


def _apply_tags_default(payload: dict[str, Any], supported: set[str], artifact_id: str, model: type | None) -> None:
    # Handle tags default — prefer model factory, fall back to artifact config
    if "tags" not in supported or "tags" in payload:
        return
    if model is not None and "tags" in model.model_fields:
        factory = getattr(model.model_fields["tags"], "default_factory", None)
        payload["tags"] = [] if factory is not None else _coerce_list(artifact_tags_default(artifact_id))
    else:
        payload["tags"] = _coerce_list(artifact_tags_default(artifact_id))


def _slugify(text: str) -> str:
    slug = ascii_slug(text) or "item"
    return slug[:100].rstrip("-")


# ---------------------------------------------------------------------------
# Artifact-level defaults (moved from ``deskops.surfaces.cli.model_introspection``, layer R4 in
# capas.md: id_pattern, status_default and tags are not field-level schema: each artifact
# model declares them as its ``__artifact__`` class attribute).
# ---------------------------------------------------------------------------


def _artifact_defaults(artifact_id: str) -> dict[str, Any]:
    from deskops.core.doc_access import ARTIFACT_MODELS

    model = ARTIFACT_MODELS.get(artifact_id)
    if model is None:
        return {}
    return dict(getattr(model, "__artifact__", {}))


def artifact_id_pattern(artifact_id: str) -> str:
    """Return the id_pattern for an artifact. E.g. 'atom-{slug}'."""
    return _artifact_defaults(artifact_id).get("id_pattern", "{slug}")


def artifact_status_default(artifact_id: str) -> str | None:
    """Return the status_default for an artifact, or None if status is not managed."""
    return _artifact_defaults(artifact_id).get("status_default")


def artifact_tags_default(artifact_id: str) -> list[str]:
    """Return the default tags for an artifact when none are provided."""
    return list(_artifact_defaults(artifact_id).get("tags", []))
