"""Shared ground of the R5 knowledge operations: store, files, graph and selectors.

The family modules (``atomos``, ``cajon``, ``mensajes``, ``registro``) build on
these helpers; like them, this module must never be imported before
``interface`` in a fresh interpreter (it reports through ``OperationError``).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from contextlib import contextmanager
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError
from sldb.api import (
    ProjectGraph,
    ProjectGraphConfig,
    SLDBStoreError,
    SLDBValidationError,
    extract_payload,
    extract_template_payload,
    frontmatter_mapping,
    indexed_documents,
    memoized_project_graph,
    normalize_address,
    project_graph,
    referrers,
    render_payload,
    rewrite_references,
    store_exists,
    transaction,
)

from ..documents import address
from ..models import RepositoryDoc
from .interface import OperationError

_DATA = Path(__file__).resolve().parents[1] / "data"
UNKNOWN_IDENTITY = "unknown-project"
ECOSYSTEM_REGISTRY_ENV = "DESKOPS_ECOSYSTEM_REGISTRY"
DEFAULT_ECOSYSTEM_REGISTRY = "~/setup/desk/registry"
RETIREMENTS_LOG = "desk/retirements.jsonl"


def _store(root: Path) -> Path:
    return root / ".sldb"


def _has_store(root: Path) -> bool:
    return store_exists(_store(root))


def _rel(root: Path, path: Path | str) -> str:
    absolute = Path(path) if Path(path).is_absolute() else root / path
    try:
        return absolute.resolve().relative_to(root).as_posix()
    except ValueError:
        return absolute.resolve().as_posix()


def _slug(text: str, fallback: str = "note") -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or fallback


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)


def _config(root: Path) -> dict[str, Any]:
    """``desk/config.json`` merged with ``desk/config.local.json`` (local wins); ``{}`` when unreadable."""

    def load(name: str) -> dict[str, Any]:
        try:
            data = json.loads((root / "desk" / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
        merged = dict(base)
        for key, value in over.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key] = merge(merged[key], value)
            else:
                merged[key] = value
        return merged

    return merge(load("config.json"), load("config.local.json"))


def _identity(root: Path) -> str:
    """The canonical identity of the desk at ``root``: its config, else its directory name."""
    claimed = str(_config(root).get("project_identity") or "").strip()
    return claimed if claimed and claimed != UNKNOWN_IDENTITY else root.name


def _sender_root() -> Path:
    """The project boundary around the current directory (nearest ``desk/`` or ``.git``)."""
    current = Path.cwd().resolve()
    for directory in (current, *current.parents):
        if (directory / "desk").is_dir() or (directory / ".git").exists():
            return directory
    return current


def _split(paths: list[Path], key: str, *, fragment: bool = False) -> tuple[list[Path], list[Path]]:
    """(exact name/stem hits, prefix hits — or case-insensitive fragment hits) for ``key``."""
    exact = [path for path in paths if key in {path.name, path.stem}]
    rest = [path for path in paths if path not in exact]
    if fragment:
        lowered = key.lower()
        return exact, [path for path in rest if lowered in path.stem.lower()]
    return exact, [path for path in rest if path.name.startswith(key) or path.stem.startswith(key)]


def _candidate_files(directories: list[Path], pattern: str) -> list[Path]:
    """Every file under ``directories`` matching ``pattern``, sorted and deduplicated."""
    found: list[Path] = []
    for directory in directories:
        if directory.is_dir():
            found.extend(sorted(directory.rglob(pattern)))
    return sorted(set(found))


def _direct_hit(directories: list[Path], selector: str) -> Path | None:
    """``selector`` as an explicit path inside ``directories`` (None when it is not one)."""
    direct = Path(selector)
    if not direct.is_absolute():
        direct = directories[0].parent.parent / selector
    if not direct.is_file():
        return None
    resolved = direct.resolve()
    inside = [directory.resolve() for directory in directories]
    if any(resolved == directory or directory in resolved.parents for directory in inside):
        return resolved
    return None


def _names(base: Path, paths: list[Path]) -> str:
    return ", ".join(path.relative_to(base).as_posix() for path in paths)


def _select_file(directories: list[Path], pattern: str, selector: str, what: str) -> Path:
    """The file ``selector`` names: an explicit path, an exact name/stem, or a unique prefix."""
    given = selector.strip()
    if not given:
        raise OperationError(f"Empty or whitespace-only selector provided for {what}.")
    if (hit := _direct_hit(directories, given)) is not None:
        return hit
    stem = Path(given).stem if "/" in given or given.endswith(".md") else given
    exact, prefix = _split(_candidate_files(directories, pattern), stem)
    base = directories[0].parent
    if len(exact) == 1:
        return exact[0]
    if exact:
        raise OperationError(f"Ambiguous {what} selector '{given}': {_names(base, exact)}")
    if len(prefix) == 1:
        return prefix[0]
    if prefix:
        raise OperationError(f"Ambiguous {what} selector '{given}': {_names(base, prefix)}")
    raise OperationError(f"No {what} matches '{given}'.")


def _frontmatter(path: Path) -> dict[str, Any]:
    return dict(frontmatter_mapping(path.read_text(encoding="utf-8")) or {})


def _payload(model: type, path: Path) -> dict[str, Any]:
    try:
        return dict(extract_payload(model, path.read_text(encoding="utf-8")))
    except Exception as exc:
        raise OperationError(f"Cannot read {path.name} as {model.__name__}: {exc}") from exc


def _raw_payload(model: type, text: str) -> dict[str, Any]:
    """The payload the model's template extracts, without validating it (for checkers)."""
    return dict(extract_template_payload(model.__template__, text))


def _validation_lines(error: ValidationError) -> list[str]:
    """One line per pydantic error; a validator's own text is kept as raised."""
    lines = []
    for item in error.errors():
        message = str(item.get("msg", ""))
        if item.get("type") == "value_error":
            lines.append(message.removeprefix("Value error, "))
            continue
        location = ".".join(str(part) for part in item.get("loc", ()))
        lines.append(f"{location}: {message}" if location else message)
    return lines


def _validated(model: type, payload: dict[str, Any]) -> dict[str, Any]:
    """``payload`` through ``model`` as JSON data; a refusal names every problem."""
    try:
        return model(**payload).model_dump(mode="json")
    except ValidationError as exc:
        raise SLDBValidationError("; ".join(_validation_lines(exc))) from exc


def _tracked_map(root: Path) -> dict[str, tuple[str, str]]:
    """``{relative path: (model, name)}`` of the tracked documents (``{}`` without a store)."""
    if not _has_store(root):
        return {}
    return {row["path"]: (row["model"], row["name"]) for row in indexed_documents(_store(root))}


def _write_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@contextmanager
def _store_tx(root: Path):
    """The store transaction (nested blocks join it); ``None`` without a store."""
    if not _has_store(root):
        yield None
        return
    with transaction(_store(root), pythonpath=str(root)) as tx:
        yield tx


def _create_doc(root: Path, model: type, name: str, payload: dict[str, Any], rel: str) -> Path:
    """Create a new document tracked in the store, inside the store transaction.

    Refuses to overwrite an existing file (``OperationError``). Runs in ``_store_tx`` so an
    enclosing transaction rolls the creation back on failure; with a store it creates the
    document under ``model.__name__``, ``name`` and ``rel``, and without a store it writes
    the rendered file alone. Returns the document path.
    """
    path = root / rel
    if path.exists():
        raise OperationError(f"Refusing to overwrite existing document: {path}")
    with _store_tx(root) as tx:
        if tx is None:
            _write_file(path, render_payload(model, payload) + "\n")
        else:
            tx.create(model.__name__, name, payload, rel)
    return path


def _rewrite_doc(root: Path, path: Path, model: type, payload: dict[str, Any]) -> None:
    """Rewrite a document through the store when tracked (joining the open transaction)."""
    rel = _rel(root, path)
    with _store_tx(root) as tx:
        if tx is not None and rel in _tracked_map(root):
            tx.update(rel, payload)
        else:
            if tx is not None:
                tx.record(rel)
            _write_file(path, render_payload(model, payload) + "\n")


def _delete_doc(root: Path, path: Path) -> None:
    """Delete a document: entry and file when tracked, else the file (recorded for rollback)."""
    rel = _rel(root, path)
    with _store_tx(root) as tx:
        if tx is not None and rel in _tracked_map(root):
            tx.delete(rel)
            return
        if tx is not None:
            tx.record(rel)
        if path.exists():
            path.unlink()


def _record_retirement(root: Path, rel: str, reason: str, refs: tuple[str, ...]) -> None:
    """Append ``(path, reason, refs)`` to ``desk/retirements.jsonl`` (rollback-safe)."""
    with _store_tx(root) as tx:
        if tx is not None:
            tx.record(RETIREMENTS_LOG)
        log = root / RETIREMENTS_LOG
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"path": rel, "reason": reason, "refs": list(refs)}, ensure_ascii=False) + "\n")


@lru_cache(maxsize=1)
def _graph_config() -> ProjectGraphConfig:
    """The packaged desk graph configuration every desk declares in its ``store.yaml``."""
    declared = yaml.safe_load((_DATA / "desk_declaration.yaml").read_text(encoding="utf-8"))
    return ProjectGraphConfig.from_mapping(declared["project_graph"])


def _graph(root: Path) -> ProjectGraph:
    """The desk's graph: the one its store declares, else the packaged one (a desk without a store)."""
    if _has_store(root):
        try:
            return project_graph(_store(root))
        except (SLDBStoreError, FileNotFoundError):
            return memoized_project_graph(_store(root), _graph_config())
    return ProjectGraph(root, _graph_config())


def _graph_name(root: Path, graph: ProjectGraph, tracked: dict[str, tuple[str, str]], path: Path) -> str | None:
    """What sldb resolves for ``path``: its tracked path, else its graph node id."""
    rel = _rel(root, path)
    if rel in tracked:
        return rel
    node = graph.nodes.lookup.by_path.get(rel)
    return node.id if node is not None else None


def _canonical(ref: str) -> str:
    """``ref`` in the canonical ``st/Modelo/nombre`` form when it is an address; otherwise unchanged."""
    try:
        parsed = normalize_address(str(ref))
    except ValueError:
        return str(ref)
    return address(parsed.model, parsed.document)


def _graph_lookup(root: Path) -> tuple[ProjectGraph, dict[str, tuple[str, str]], dict[str, str]]:
    """(graph, tracked map, ``model:name`` -> path) for reference reads and rewrites."""
    tracked = _tracked_map(root)
    by_ref = {address(model, name): rel for rel, (model, name) in tracked.items()}
    return _graph(root), tracked, by_ref


def _inbound(root: Path, path: Path, *, exclude: tuple[Path, ...] = ()) -> list[str]:
    """Where the document at ``path`` is referenced from: ``<path> (<field>)`` or ``<path>:<line>``."""
    graph, tracked, by_ref = _graph_lookup(root)
    target = _graph_name(root, graph, tracked, path)
    if target is None:
        return []
    store = _store(root) if _has_store(root) else None
    skip = {_rel(root, item) for item in (path, *exclude)}
    locations = []
    for ref in referrers(store, target, graph=graph):
        if ref.origin == "schema":
            holder = by_ref.get(_canonical(ref.source), ref.source)
            location = f"{holder} ({ref.field})"
        else:
            holder, location = ref.source, ref.location or ref.source
        if holder not in skip:
            locations.append(location)
    return locations


def _rewrite_inbound(root: Path, source: Path, target: Path, *, exclude: tuple[Path, ...] = ()) -> list[str]:
    """Point every reference to ``source`` at ``target``; where each change landed."""
    graph, tracked, by_ref = _graph_lookup(root)
    old = _graph_name(root, graph, tracked, source)
    if old is None:
        return []
    new = _graph_name(root, graph, tracked, target)
    if new is None:
        raise OperationError(f"{_rel(root, target)} is neither a tracked document nor a desk graph node.")
    skip = [_rel(root, item) for item in (source, *exclude)]
    excluded = [name for name in skip if name in tracked] if _has_store(root) else skip
    with _store_tx(root) as tx:
        report = rewrite_references(
            _store(root) if _has_store(root) else None,
            old,
            new,
            transaction=tx,
            pythonpath=str(root),
            graph=graph,
            excluded_sources=excluded,
        )
    changed = []
    for change in report.changed:
        if change.get("field"):
            changed.append(f"{by_ref.get(_canonical(change['source']), change['source'])} ({change['field']})")
        else:
            changed.append(str(change.get("location") or change["source"]))
    return list(dict.fromkeys(changed))


def _ecosystem_registry_dir() -> Path:
    """The ecosystem registry: ``$DESKOPS_ECOSYSTEM_REGISTRY``, else ``~/setup/desk/registry``."""
    return Path(os.environ.get(ECOSYSTEM_REGISTRY_ENV, "").strip() or DEFAULT_ECOSYSTEM_REGISTRY).expanduser()


def _registry_entries(desk_root: Path, eco_root: Path) -> list[dict[str, Any]]:
    """Read one ``repo-*.md`` registry: id, source file and resolved repo root per entry.

    ``desk_root`` supplies the ``registry/`` directory and ``eco_root`` resolves relative
    repo paths (absolute paths expand ``~``). Returns ``[]`` when the registry directory is
    absent. The same reader serves a desk's local registry and the ecosystem registry used
    by cross-desk lookups; raises ``SLDBStoreError`` when two entries share an id or a
    resolved root.
    """
    registry = desk_root / "registry"
    if not registry.is_dir():
        return []
    entries = []
    for path in sorted(registry.glob("repo-*.md")):
        payload = _payload(RepositoryDoc, path)
        repo_id = str(payload.get("id") or path.stem.removeprefix("repo-"))
        raw = payload.get("path")
        if not raw:
            repo_root = None
        else:
            candidate = Path(str(raw)).expanduser()
            repo_root = candidate.resolve() if candidate.is_absolute() else (eco_root / candidate).resolve()
        entries.append({"id": repo_id, "source": path.resolve(), "root": repo_root})
    by_id: dict[str, list[dict[str, Any]]] = {}
    for entry in entries:
        by_id.setdefault(entry["id"], []).append(entry)
    for repo_id, matches in by_id.items():
        if len(matches) > 1:
            locations = ", ".join(str(item["source"]) for item in matches)
            raise SLDBStoreError(f"Duplicate repository id '{repo_id}' in registry: {locations}.")
    by_root: dict[Path, list[dict[str, Any]]] = {}
    for entry in entries:
        if entry["root"] is not None:
            by_root.setdefault(entry["root"], []).append(entry)
    for repo_root, matches in by_root.items():
        if len(matches) > 1:
            ids = ", ".join(f"{item['id']} [{item['source']}]" for item in matches)
            raise SLDBStoreError(f"Duplicate repository root '{repo_root}' in registry: {ids}.")
    return entries


def _missing_repo_message(repo_id: str, entries: list[dict[str, Any]]) -> str:
    found = ", ".join(sorted(item["id"] for item in entries)) if entries else "none"
    return (
        f"Repository id '{repo_id}' not found in registry (found: {found}). Supported path: run "
        f"'deskops repo register {repo_id} <path>' or add an entry to the ecosystem registry."
    )
