"""Turn CLI arguments into artifact payloads.

This module is CLI-only: it translates argparse namespaces into the dicts the
operations/service layer consumes. It may import from ``deskops.operations``
(for the artifact model registry); ``deskops.operations`` must not import it,
so the dependency stays one-way.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from deskops.operations import ARTIFACT_MODELS

# (arg attribute, payload key) for every scalar/list option copied verbatim.
_TASK_INPUT_FIELDS: tuple[tuple[str, str], ...] = (
    ("title", "title"),
    ("why", "why"),
    ("goal", "goal"),
    ("scope", "scope"),
    ("implementation_path", "implementation_path"),
    ("done_when", "done_when"),
    ("validation", "validation"),
    ("depends_on", "depends_on"),
    ("task_type", "task_type"),
    ("evidence", "closeout_evidence"),
    ("inherits_from", "inherits_from"),
    ("atom", "atoms"),
    ("pointers", "pointers"),
)


def _apply_task_input_fields(payload: dict[str, Any], args: Any) -> None:
    """Copy each supplied task option onto the payload, under its payload key."""
    for attr, key in _TASK_INPUT_FIELDS:
        value = getattr(args, attr, None)
        if value:
            payload[key] = value
    if getattr(args, "inherit_acceptance_context", False):
        payload["inherit_acceptance_context"] = True


def parse_task_input(args: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if getattr(args, "from_yaml", None):
        payload.update(_load_yaml_mapping(Path(args.from_yaml)))
    elif getattr(args, "payload", None):
        payload.update(_load_json_mapping(args.payload))
    _ensure_string_list_items(payload)
    _apply_task_input_fields(payload, args)
    return payload


_TASK_STRING_LIST_FIELDS = (
    "validation",
    "depends_on",
    "inherits_from",
    "atoms",
    "evidence",
    "closeout_evidence",
    "references",
    "pointers",
)


def _ensure_string_list_items(payload: dict[str, Any]) -> None:
    """Reject non-string items in list fields (e.g. unquoted ``a: b`` read as a dict)."""
    for field in _TASK_STRING_LIST_FIELDS:
        value = payload.get(field)
        if not isinstance(value, list):
            continue
        for index, item in enumerate(value):
            if not isinstance(item, str):
                kind = type(item).__name__
                raise ValueError(
                    f"Field '{field}' item {index} must be a string, got {kind}: {item!r}. "
                    f"If the item contains ': ' (colon and space), wrap it in quotes."
                )


def parse_artifact_input(artifact_id: str, args: Any) -> dict[str, Any]:
    """Parse a raw payload for artifact creation.

    YAML payload (--from-yaml) is loaded first, then CLI args override it.
    Field names come from the Pydantic model (the single source of truth),
    not from the YAML spec's fields list.
    """
    payload: dict[str, Any] = {}
    if getattr(args, "from_yaml", None):
        payload.update(_load_yaml_mapping(Path(args.from_yaml)))

    model = ARTIFACT_MODELS.get(artifact_id)
    if model is not None:
        # Iterate over model fields, not YAML spec fields
        field_names = list(model.model_fields)
        if artifact_id == "artifact.atom":
            from deskops.core.models import ATOM_TYPE_MODELS

            field_names += ["atom_type"] + [
                name
                for type_model in ATOM_TYPE_MODELS.values()
                for name in type_model.model_fields
                if name not in field_names
            ]
        for field_name in field_names:
            if field_name == "id":
                continue  # id is generated from slug
            value = getattr(args, field_name, None)
            if isinstance(value, list) and value:
                payload[field_name] = list(value)
            elif value is not None and not isinstance(value, list):
                payload[field_name] = value

    return payload


def _load_yaml_mapping(path: Path) -> dict[str, Any]:
    # Legítimo: es la entrada YAML que el usuario pasa por CLI, no un documento de un store.
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML payload in {path}: {exc}") from exc
    return _ensure_mapping_payload(payload, f"YAML payload in {path}")


def _load_json_mapping(raw: str) -> dict[str, Any]:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON payload: {exc.msg}") from exc
    return _ensure_mapping_payload(payload, "JSON payload")


def _ensure_mapping_payload(payload: Any, label: str) -> dict[str, Any]:
    if not isinstance(payload, dict):
        kind = type(payload).__name__
        raise ValueError(f"{label} must be a mapping/object, got {kind}")
    return dict(payload)
