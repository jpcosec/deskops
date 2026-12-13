"""Compile raw task/artifact payloads into normalized payloads, with defaults from the models."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from typing import Any

from pydantic.fields import PydanticUndefined

from deskops.core.models.task import TaskDoc
from deskops.core.models.task_types import declared_evidence_list
from deskops.core.slugs import ascii_slug


@dataclass(slots=True)
class CompiledTaskSpec:
    task_payload: dict[str, Any]


@dataclass(slots=True)
class CompiledArtifactSpec:
    artifact_payload: dict[str, Any]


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
        "status": str(raw_payload.get("status") or artifact.get("status_default") or "draft"),
        "why": str(raw_payload.get("why") or "Not provided."),
        "goal": str(raw_payload.get("goal") or ""),
        "scope": str(raw_payload.get("scope") or ""),
        "references": _coerce_list(raw_payload.get("references") or []),
        "depends_on": _coerce_list(raw_payload.get("depends_on") or []),
        "pills": _coerce_list(raw_payload.get("pills") or []),
        "files": _coerce_list(raw_payload.get("files") or []),
        "pointers": _coerce_list(raw_payload.get("pointers") or []),
        "implementation_path": str(raw_payload.get("implementation_path") or ""),
        "validation": _coerce_list(raw_payload.get("validation") or []),
        "done_when": str(raw_payload.get("done_when") or ""),
        "history": _coerce_list(raw_payload.get("history") or []),
        "tags": _coerce_list(raw_payload.get("tags") or list(artifact.get("tags") or [])),
        "task_type": str(raw_payload.get("task_type") or ""),
        "inherits_from": _coerce_list(raw_payload.get("inherits_from") or []),
        "inherit_acceptance_context": bool(raw_payload.get("inherit_acceptance_context") or False),
        "atoms": _coerce_list(raw_payload.get("atoms") or []),
        "from_drawer": str(raw_payload.get("from_drawer") or ""),
        "closeout_evidence": declared_evidence_list(raw_payload.get("closeout_evidence")),
    }
    task_payload["current_node"] = str(raw_payload.get("current_node") or entry_node)
    return CompiledTaskSpec(task_payload=task_payload)


def compile_artifact_spec(  # noqa: C901  funcion legada compleja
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

    display_value = raw_payload.get("title") or raw_payload.get("name") or raw_payload.get("id")
    if display_value is None:
        raise KeyError(f"Payload for {artifact_id} must include 'title', 'name', or 'id'")
    title = str(display_value).strip()
    if not title:
        raise ValueError(f"Payload for {artifact_id} has empty title/name/id after stripping whitespace")
    slug = _slugify(title)

    id_pattern = artifact_id_pattern(artifact_id)
    doc_id = str(raw_payload.get("id") or id_pattern.format(slug=slug))

    supported = set(model_fields or [])
    payload: dict[str, Any] = {"id": doc_id}
    if "title" in supported:
        payload["title"] = title

    model = model or ARTIFACT_MODELS.get(artifact_id)
    if model is not None:
        for field_name, field_info in model.model_fields.items():
            if field_name == "id":
                continue  # already handled

            # Value from raw_payload overrides everything
            if field_name in raw_payload and raw_payload[field_name] is not None:
                payload[field_name] = raw_payload[field_name]
                continue

            # Apply defaults from the Pydantic model
            default = field_info.default
            if default is PydanticUndefined:
                factory = getattr(field_info, "default_factory", None)
                if factory is not None:
                    payload[field_name] = []  # default_factory=list
                # else: required field, leave as None (model validation handles it)
            elif isinstance(default, str):
                payload[field_name] = default
            elif isinstance(default, (list, tuple)):
                payload[field_name] = list(default)
            # else: other default types — leave for model validation

    # Handle status_default from the artifact config (not in the model); an artifact
    # that declares none (atom, materialization) keeps the historical "active".
    if "status" in supported and "status" not in payload:
        status_default = artifact_status_default(artifact_id)
        payload["status"] = "active" if status_default is None else str(status_default)

    # Handle tags default — prefer model factory, fall back to artifact config
    if "tags" in supported and "tags" not in payload:
        # Check if model has default_factory for tags
        if model is not None and "tags" in model.model_fields:
            field_info = model.model_fields["tags"]
            factory = getattr(field_info, "default_factory", None)
            if factory is not None:
                payload["tags"] = []
            else:
                payload["tags"] = _coerce_list(artifact_tags_default(artifact_id))
        else:
            payload["tags"] = _coerce_list(artifact_tags_default(artifact_id))

    return CompiledArtifactSpec(artifact_payload=payload)


def _coerce_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    if value in (None, ""):
        return []
    return [str(value)]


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
