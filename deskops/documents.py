"""Minimal document access: create, read, update one field by selector, in one transaction."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sldb.api import Address, format_address, indexed_documents, normalize_address, runtime_document, transaction

from . import models

_FOLDERS = {
    "PillDoc": "desk/contexts",
    "RitualDoc": "desk/rituals",
    "AtomDoc": "desk/atoms",
    "AtomAdrDoc": "desk/atoms",
    "ProtoAtomDoc": "desk/atoms",
    "CrossroadDoc": "desk/atoms",
    "MaterializationContractDoc": "desk/materializations",
    "RoleDoc": "desk/roles",
    "RuntimeProfileDoc": "desk/runtimes",
    "RunDoc": "runs/subagents",
    "RepositoryDoc": "desk/registry",
    "StepDoc": "desk/steps",
    "DeskFAQDoc": "desk/faq",
    "InboxNoteDoc": "desk/inbox",
    "ReviewDoc": "desk/reviews",
    "CommentDoc": "desk/comments",
    "BoardDoc": "desk/tasks",
}


def address(modelo: str, nombre: str) -> str:
    """The canonical sldb address ``st/<Modelo>/<nombre>`` of a document."""
    return format_address(Address(model=modelo, document=nombre))


def name_of(ref: str) -> str:
    """The document name of an address (canonical or old spelling); a bare name is returned as is."""
    try:
        return str(normalize_address(str(ref)).document)
    except ValueError:
        return str(ref)


def _store(root: str | Path) -> Path:
    return Path(root).resolve() / ".sldb"


def _default_path(model_name: str, payload: dict[str, Any]) -> str:
    doc_id = str(payload.get("id") or payload.get("name") or "document")
    if model_name.startswith("Task"):
        folder = "desk/drawer/tasks" if payload.get("status") == "deferred" else "desk/tasks"
    else:
        folder = _FOLDERS.get(model_name, "desk")
    return f"{folder}/{doc_id}.md"


def _with_artifact_defaults(model_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    """The creation defaults the model declares (``__artifact__``/``__state_machine__``), when absent."""
    result = dict(payload)
    model = getattr(models, model_name, None)
    artifact = getattr(model, "__artifact__", None) or {}
    if artifact.get("status_default") is not None and "status" in getattr(model, "model_fields", {}):
        result.setdefault("status", artifact["status_default"])
    machine = getattr(model, "__state_machine__", None) or {}
    if machine.get("initial"):
        result.setdefault(
            machine["initial_field"] if "initial_field" in machine else "current_node", machine["initial"]
        )
        result.setdefault("history", [])
    return result


def _split_selector(selector: str) -> tuple[str, str]:
    """(model, name) of a ``st/Modelo/nombre`` or ``Modelo:nombre`` selector; ("", "") for a bare name."""
    if ":" not in selector and "/" not in selector:
        return "", ""
    try:
        parsed = normalize_address(selector)
    except ValueError:
        return "", ""
    return str(parsed.model or ""), str(parsed.document or "")


def resolve(root: str | Path, selector: str) -> dict[str, str]:
    """The indexed document ``selector`` names: exact id, ``Tipo:id``, or a unique prefix.

    Scans the store's indexed documents (``indexed_documents``). When ``selector`` has a
    known model name before ``:``, returns that model's document with the exact name or
    raises ``LookupError``. Otherwise resolves an exact name match, then a unique name
    prefix; multiple exact matches, an ambiguous prefix or no match raise ``LookupError``.
    """
    rows = indexed_documents(_store(root))
    model_name, name = _split_selector(selector)
    if model_name and hasattr(models, model_name):
        exact = [row for row in rows if row["model"] == model_name and row["name"] == name]
        if exact:
            return exact[0]
        raise LookupError(f"no document {selector!r} in the store")
    exact = [row for row in rows if row["name"] == selector]
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        raise LookupError(f"selector {selector!r} matches {len(exact)} documents; use Tipo:id")
    prefix = [row for row in rows if row["name"].startswith(selector)]
    if len(prefix) == 1:
        return prefix[0]
    if len(prefix) > 1:
        raise LookupError(f"selector {selector!r} is an ambiguous prefix ({len(prefix)} documents)")
    raise LookupError(f"no document matches selector {selector!r}")


def read(root: str | Path, selector: str) -> dict[str, Any]:
    """The payload (as data) of the document ``selector`` names."""
    row = resolve(root, selector)
    doc = runtime_document(_store(root), str(Path(root).resolve()), address(row['model'], row['name']))
    return dict(doc.payload)


def create(
    root: str | Path,
    model_name: str,
    payload: dict[str, Any],
    *,
    path: str | Path | None = None,
    name: str | None = None,
) -> dict[str, str]:
    """Create a document of ``model_name`` from ``payload`` in one transaction; returns its index row."""
    payload = _with_artifact_defaults(model_name, payload)
    doc_name = name or str(payload.get("id") or payload.get("name") or Path(str(path)).stem)
    rel = str(path) if path is not None else _default_path(model_name, payload)
    with transaction(_store(root)) as tx:
        tx.create(model_name, doc_name, payload, path=rel)
    return resolve(root, address(model_name, doc_name))


def update_field(root: str | Path, selector: str, field: str, value: Any) -> dict[str, Any]:
    """Set one field of the selected document, in one transaction; returns the new payload."""
    row = resolve(root, selector)
    payload = read(root, selector)
    payload[field] = value
    with transaction(_store(root)) as tx:
        tx.update(row["path"], payload)
    return read(root, selector)
