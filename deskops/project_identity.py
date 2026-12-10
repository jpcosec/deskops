"""The desk's ``desk/config.json``: the desk format and the project identity it records."""

from __future__ import annotations

import json
from pathlib import Path
import re


from deskops.constants import CURRENT_DESK_FORMAT


def write_or_patch_config(root: Path) -> str | None:
    """Patch an existing ``desk/config.json`` to the current desk format and identity.

    The file itself is a seed, written by ``seed_desk`` before this runs; a missing one is left
    alone (this is migration, not scaffold).
    """
    config_path = root / "desk" / "config.json"
    if not config_path.exists():
        return None

    data: dict[str, object]
    try:
        payload = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        payload = {}

    if not isinstance(payload, dict):
        payload = {}

    data = dict(payload)
    versions = data.get("versions")
    if not isinstance(versions, dict):
        versions = {}
    versions = dict(versions)
    versions["desk_format"] = CURRENT_DESK_FORMAT
    data["versions"] = versions
    data.setdefault("project_identity", root.name)

    rendered = json.dumps(data, indent=2) + "\n"
    if config_path.read_text(encoding="utf-8") != rendered:
        config_path.write_text(rendered, encoding="utf-8")
        return "updated"
    return None


IDENTITY_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def read_project_identity(root: Path) -> str | None:
    """The ``project_identity`` declared in ``desk/config.json`` (None when absent or unreadable)."""
    config_path = root / "desk" / "config.json"
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    value = data.get("project_identity") if isinstance(data, dict) else None
    return value if isinstance(value, str) else None


def set_project_identity(root: Path, identity: str) -> str | None:
    """Rewrite only ``project_identity`` in ``desk/config.json``; returns the previous value."""
    from deskops.errors import UsageError

    if not IDENTITY_SLUG.match(identity):
        raise UsageError(
            f"Invalid project identity '{identity}': use a slug (lowercase letters, digits and hyphens)."
        )
    config_path = root / "desk" / "config.json"
    if not config_path.is_file():
        raise UsageError(f"No desk/config.json under {root}")
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise UsageError(f"desk/config.json is not valid JSON: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise UsageError("desk/config.json must hold a JSON object.")
    previous = data.get("project_identity")
    data["project_identity"] = identity
    config_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return previous if isinstance(previous, str) else None
