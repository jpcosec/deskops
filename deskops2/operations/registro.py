"""R5 ecosystem registry: registering repos, identity and path/topic ownership."""

from __future__ import annotations

import fnmatch
import json
import os
import re
from pathlib import Path
from typing import Any

from sldb.api import SLDBStoreError, SLDBValidationError, render_payload

from ..models import RepositoryDoc
from ._comun import (
    UNKNOWN_IDENTITY,
    _config,
    _ecosystem_registry_dir,
    _has_store,
    _missing_repo_message,
    _payload,
    _registry_entries,
    _rel,
    _slug,
    _store_tx,
    _validated,
)
from .interface import OperationError, _operation

_IDENTITY_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _csv(raw: str | None) -> list[str]:
    return [item for part in (raw or "").split(",") if (item := part.strip())]


@_operation(writes=True, cli=("repo", "register"), surfaces=("cli",))
def repo_register(
    name: str,
    path: str = "",
    *,
    path_option: str = "",
    id: str = "",
    description: str = "",
    tags: str = "",
    owns_paths: str = "",
    owns_topics: str = "",
    root: str = ".",
) -> list[str]:
    """Register a repository in this desk's registry and track it in SLDB.

    Requires a repository path as positional ``path`` or ``path_option`` (relative paths
    resolve under ``root``, ``~`` expands), a desk store, and a slug id from ``id`` or
    ``name``. Refuses an existing ``desk/registry/repo-<id>.md``, a root already registered
    under another entry, and validation failures, with actionable ``OperationError``
    messages. Writes the ``RepositoryDoc`` (name, id, relative path, active status,
    description, tags, ``owns_paths``, ``owns_topics``) and tracks it as ``repo-<id>`` in one
    store transaction; returns the written path and tracked name lines.
    """
    root_path = Path(root).resolve()
    given = path_option or path
    if not given:
        raise OperationError(
            "repository path is required. Use 'deskops2 repo register <name> <path>' (--path-option works too)."
        )
    repo_id = id.strip() or _slug(name, fallback="repo")
    if not _has_store(root_path):
        raise OperationError("No store found to anchor the registry.")
    candidate = Path(given).expanduser()
    resolved = candidate.resolve() if candidate.is_absolute() else (root_path / candidate).resolve()
    desk = root_path / "desk"
    output = desk / "registry" / f"repo-{repo_id}.md"
    if output.exists():
        raise OperationError(f"Repository file already exists at {output}")
    # The id is unique by filename, and the store rejects a re-tracked name: only the root needs a check.
    for entry in _registry_entries(desk, root_path):
        if entry["root"] is not None and resolved == entry["root"]:
            raise OperationError(
                f"Repository root '{resolved}' is already registered as '{entry['id']}' by {entry['source']}."
            )
    payload = {
        "name": name,
        "id": repo_id,
        "path": Path(os.path.relpath(resolved, (desk / "registry").resolve().parent.parent)).as_posix(),
        "status": "active",
        "description": description or f"Repository for {name}.",
        "tags": _csv(tags),
        "owns_paths": _csv(owns_paths),
        "owns_topics": _csv(owns_topics),
    }
    try:
        data = _validated(RepositoryDoc, payload)
    except SLDBValidationError as exc:
        raise OperationError(f"Repository registration failed validation: {exc}") from exc
    with _store_tx(root_path) as tx:
        assert tx is not None
        output.parent.mkdir(parents=True, exist_ok=True)
        tx.write_file(_rel(root_path, output), (render_payload(RepositoryDoc, data) + "\n").encode("utf-8"))
        tx.track(_rel(root_path, output), "RepositoryDoc", f"repo-{repo_id}")
    return [f"Wrote {output}", f"Tracked 'repo-{repo_id}'"]


def _whoami(root: Path) -> str:
    """Canonical identity of the repo at ``root``: config checked against its registry.

    Reads ``project_identity`` from desk config (``unknown-project`` raises
    ``SLDBStoreError``) and the local registry entries. With no entries it returns the
    claimed id; otherwise the id must exist in the registry, ``root`` must sit under a
    registered root, and the claimed id must match that root's entry, or ``SLDBStoreError``
    explains the mismatch (with the missing-repo fix when unknown).
    """
    entries = _registry_entries(root / "desk", root)
    claimed = str(_config(root).get("project_identity") or UNKNOWN_IDENTITY).strip() or UNKNOWN_IDENTITY
    by_root = next(
        (entry for entry in entries if entry["root"] is not None and root.is_relative_to(entry["root"])),
        None,
    )
    if claimed == UNKNOWN_IDENTITY:
        raise SLDBStoreError("Desk config project_identity is not established (found 'unknown-project').")
    if not entries:
        return claimed
    if not any(entry["id"] == claimed for entry in entries):
        raise SLDBStoreError(_missing_repo_message(claimed, entries))
    if by_root is None:
        raise SLDBStoreError(
            f"Current repository root '{root}' is not registered in the ecosystem registry. Supported path: run "
            f"'deskops2 repo register {claimed} {root}' or add an entry to the ecosystem registry."
        )
    if claimed != by_root["id"]:
        raise SLDBStoreError(
            f"Desk config project_identity '{claimed}' disagrees with registry root match "
            f"'{by_root['id']}' for '{root}'."
        )
    return claimed


@_operation(writes=True, cli=("repo", "whoami"), surfaces=("cli",))
def repo_whoami(*, set: str = "", root: str = ".") -> str:
    """Print or change the canonical project identity for the current repository.

    With ``set``, validates it as a lowercase slug, requires ``desk/config.json`` to be a JSON
    object, writes ``project_identity`` (keeping other keys) and returns
    ``project_identity: <old> -> <new>`` without checking the registry. Without ``set``
    returns the identity resolved by ``_whoami`` against the registry, converting
    ``SLDBStoreError`` into ``OperationError``.
    """
    root_path = Path(root).resolve()
    if set:
        if not _IDENTITY_SLUG.match(set):
            raise OperationError(
                f"Invalid project identity '{set}': use a slug (lowercase letters, digits and hyphens)."
            )
        config_path = root_path / "desk" / "config.json"
        if not config_path.is_file():
            raise OperationError(f"No desk/config.json under {root_path}")
        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise OperationError(f"desk/config.json is not valid JSON: {exc.msg}") from exc
        if not isinstance(data, dict):
            raise OperationError("desk/config.json must hold a JSON object.")
        previous = data.get("project_identity")
        data["project_identity"] = set
        config_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return f"project_identity: {previous} -> {set}"
    try:
        return _whoami(root_path)
    except SLDBStoreError as exc:
        raise OperationError(str(exc)) from exc


def _owner_entries(root: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Registry entries by id (local wins over ecosystem) and their payloads."""
    eco_dir = _ecosystem_registry_dir()
    entries = {entry["id"]: entry for entry in _registry_entries(eco_dir.parent, eco_dir.parent.parent)}
    for entry in _registry_entries(root / "desk", root):
        entries[entry["id"]] = entry
    owners = {repo_id: _payload(RepositoryDoc, entry["source"]) for repo_id, entry in entries.items()}
    return entries, owners


def _glob_covers(pattern: str, rel: str) -> bool:
    pattern = pattern.rstrip("/")
    if fnmatch.fnmatchcase(rel, pattern):
        return True
    parts = rel.split("/")
    return any(fnmatch.fnmatchcase("/".join(parts[:index]), pattern) for index in range(1, len(parts)))


def _owner_rel(target: str, eco_root: Path) -> str | None:
    """``target`` relative to the ecosystem root (None when it escapes it)."""
    path = Path(target).expanduser()
    if not path.is_absolute():
        return Path(os.path.normpath(target)).as_posix()
    try:
        return path.resolve().relative_to(eco_root).as_posix()
    except ValueError:
        return None


def _owner_by_root(entries: dict[str, dict[str, Any]], absolute: Path) -> list[str]:
    """Repo ids of the deepest registered root containing ``absolute``."""
    deepest, matches = -1, []
    for entry in entries.values():
        if entry["root"] is None or not (absolute == entry["root"] or entry["root"] in absolute.parents):
            continue
        depth = len(entry["root"].parts)
        if depth > deepest:
            deepest, matches = depth, [entry["id"]]
        elif depth == deepest and entry["id"] not in matches:
            matches.append(entry["id"])
    return matches


def _owner_by_pattern(owners: dict[str, dict[str, Any]], rel: str | None) -> list[str]:
    """Repo ids owning ``rel`` through their ``owns_paths`` (longest pattern wins)."""
    best, matches = -1, []
    for repo_id, payload in owners.items():
        for pattern in payload.get("owns_paths") or []:
            if rel is None or not _glob_covers(pattern, rel):
                continue
            if len(pattern) > best:
                best, matches = len(pattern), [repo_id]
            elif len(pattern) == best and repo_id not in matches:
                matches.append(repo_id)
    return matches


@_operation(cli=("owner",), surfaces=("cli",))
def owner(target: str, *, root: str = ".") -> str:
    """Print the id of the repo that owns a path or a topic.

    Loads ecosystem registry entries, then this desk's local registry entries (local wins by
    id). Tries ``owns_paths`` glob patterns relative to the ecosystem root (longest pattern
    wins); if none match and ``target`` looks like a path, uses the deepest registered repo
    root containing it; else matches ``owns_topics``. Raises ``OperationError`` with the
    sorted ids when several repos match, or ``sin dueno`` when none does.
    """
    root_path = Path(root).resolve()
    entries, owners = _owner_entries(root_path)
    eco_root = _ecosystem_registry_dir().parent.parent
    matches = _owner_by_pattern(owners, _owner_rel(target, eco_root))
    if not matches and ("/" in target or target.startswith((".", "~")) or Path(target).exists()):
        path = Path(target).expanduser()
        absolute = (path if path.is_absolute() else eco_root / path).resolve()
        matches = _owner_by_root(entries, absolute)
    if not matches:
        matches = [repo_id for repo_id, payload in owners.items() if target in (payload.get("owns_topics") or [])]
    if not matches:
        raise OperationError("sin dueno")
    if len(matches) > 1:
        raise OperationError("\n".join(sorted(matches)))
    return matches[0]


@_operation(cli=("desk", "list"))
def desk_list(*, root: str = ".") -> dict[str, Any]:
    """List the desks of the registry of ``root`` (repos with a ``desk/tasks/Board.md``) and which one is ``root``."""
    root_path = Path(root).resolve()
    errors: list[dict[str, str]] = []
    try:
        entries = _registry_entries(root_path / "desk", root_path)
    except Exception as exc:  # noqa: BLE001 - an unreadable registry is reported, not fatal
        entries = []
        errors.append({"reference": str(root_path / "desk" / "registry"), "cause": f"Registry unreadable: {exc}"})
    desks = [
        {"id": entry["id"], "path": str(entry["root"])}
        for entry in entries
        if entry["root"] is not None and (entry["root"] / "desk" / "tasks" / "Board.md").is_file()
    ]
    default = next((desk["id"] for desk in desks if Path(desk["path"]) == root_path), None)
    if default is None:
        default = root_path.name
        desks.insert(0, {"id": default, "path": str(root_path)})
    for desk in desks:
        desk["default"] = desk["id"] == default
    return {"desks": desks, "default": default, "registry": str(root_path / "desk" / "registry"), "errors": errors}
