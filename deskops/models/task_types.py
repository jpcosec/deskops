"""Task types: declared as data (data/task_types.yaml), generated and registered by sldb.

There is no Python class per type: install_package generates each declared type over its base,
and a desk adds its own with sldb.api.create_model (base TaskDoc). Which types a desk has is
read from its store (``deskops.documents.task_models``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

_TYPES_FILE = Path(__file__).resolve().parents[1] / "data" / "task_types.yaml"


def task_type_declarations() -> list[dict[str, Any]]:
    """The factory task types as sldb ``ModelDeclaration`` mappings."""
    return [
        {
            "name": row["name"],
            "base": row["base"],
            "example": {"status": "draft"},  # what TaskDoc's lifecycle check accepts for the roundtrip
            "fields": [
                {
                    "name": "task_type",
                    "type": "str",
                    "enum": [row["kind"]],
                    "default": row["kind"],
                    "description": f"Workflow task type; fixed to {row['kind']!r}: {row['about']}.",
                }
            ],
        }
        for row in yaml.safe_load(_TYPES_FILE.read_text(encoding="utf-8"))
    ]


CLOSEOUT_EVIDENCE_KINDS = ("tests", "commit", "atom", "materialization", "document", "external")


def declared_evidence_list(value: object) -> list[str]:
    """The stored ``closeout_evidence`` as plain strings; the vocabulary is checked by the model."""
    if isinstance(value, list):
        items = [str(item) for item in value]
    elif value in (None, ""):
        items = []
    else:
        items = [str(value)]
    return [item.strip() for item in items if item.strip()]


REQUIRED_TASK_FIELDS = ("title", "goal", "scope")


def validate_task_draft(given: dict[str, Any], kinds: dict[str, Any]) -> str:
    """Complete a creation draft (a drawer draft's goal/scope default to its title) and return
    its registered task type; raises ValueError with the operation's refusal when it cannot."""
    for field in REQUIRED_TASK_FIELDS:
        if not str(given.get(field) or "").strip():
            if field != "title" and given.get("from_drawer"):
                given[field] = str(given.get("title") or "")
                continue
            raise ValueError(f"add task requires a {field}: pass --{field.replace('_', '-')}")
    kind = str(given.get("task_type") or "task.code")
    if kind not in kinds:
        raise ValueError(f"{kind!r} is not a registered task type (registered: {', '.join(sorted(kinds))})")
    return kind
