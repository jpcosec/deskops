"""Reading, writing and resolving the documents of one desk.

Every function takes the repository ``root`` (the directory that holds ``desk/``) and
works on the desk documents under it: parse a document into its model payload, write
one through ``sldb.api.transaction``, resolve a selector to a file, read a task with
its inherited context, or list the artifacts of one kind. ``DeskopsOperations`` is a
facade over these functions and the services; the services call them directly.

Writes: every document write of deskops goes through the desk's ``sldb.api.transaction``
(``desk_transaction``), so a service that writes several documents wraps them in one block
and a failure anywhere restores them all. An update of a tracked document carries
``expected_source_hash``: the hash of the text ``read_doc`` read from the file, so a
document the store rewrote in between is refused with the deskops conflict message and
nothing is written. A document edited by hand before that read keeps the hash of the
edited text, so the next deskops edit of it goes through and preserves the hand edit.
"""

from __future__ import annotations

import copy
import fnmatch
import hashlib
import json
import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from sldb.api import (
    ConflictError,
    Transaction,
    extract_payload,
    find_structural_noise,
    index_generation,
    indexed_entries,
    indexed_model_bases,
    indexed_payload,
    indexed_payloads,
    parse_data_value,
    split_markdown_nodes,
    stale_checked_once,
    store_exists,
    transaction,
    undeclared_frontmatter_keys,
)
from sldb.api import render_payload as render_model_markdown

from deskops.core.atom_tags import axis_folder, folder_axis_value, load_namespaces
from deskops.core.config import DeskConfig

# CC35b-a3: untracked surface, resolved on disk
from deskops.core.desk_paths import not_found_message, relative_candidates, resolve_selector, selector_stem
from deskops.core.doc_readability import is_unreadable_by_model, unread_section_fields
from deskops.core.errors import DomainError
from deskops.core.models import (
    ATOM_TYPE_MODELS,
    AtomDoc,
    BoardDoc,
    DeskFAQDoc,
    InboxNoteDoc,
    MaterializationContractDoc,
    PillDoc,
    RepositoryDoc,
    ReviewDoc,
    RitualDoc,
    RoleDoc,
    RuntimeProfileDoc,
    StepDoc,
    TaskDoc,
)
from deskops.core.models.validation import validated
from deskops.core.paths import package_pythonpath
from deskops.core.slugs import ascii_slug, slug_form  # noqa: F401  (slug_form lives in slugs; re-exported here)
from deskops.core.specs import compile_artifact_spec, compile_task_spec
from deskops.core.tag_vocabulary import dropped_tags
from deskops.core.task_view import Task
from deskops.core.util import _coerce_list as coerce_list
from deskops.core.util import frontmatter

if TYPE_CHECKING:
    from deskops.core.effects import DeskSeeder

ARTIFACT_MODELS = {
    "artifact.task": TaskDoc,
    "artifact.pill": PillDoc,
    "artifact.ritual": RitualDoc,
    "artifact.board": BoardDoc,
    "artifact.atom": AtomDoc,
    "artifact.materialization": MaterializationContractDoc,
    "artifact.repository": RepositoryDoc,
    "artifact.review": ReviewDoc,
    "artifact.inbox_note": InboxNoteDoc,
    "artifact.faq": DeskFAQDoc,
    "artifact.step": StepDoc,
    "artifact.role": RoleDoc,
    "artifact.runtime_profile": RuntimeProfileDoc,
}

ARTIFACT_PATHS = {
    "artifact.task": "tasks",
    "artifact.pill": "contexts",
    "artifact.ritual": "rituals",
    "artifact.board": "tasks",
    "artifact.atom": "atoms",
    "artifact.materialization": "materializations",
    "artifact.repository": "registry",
    "artifact.review": "reviews",
    "artifact.inbox_note": "inbox",
    "artifact.faq": "faq",
    "artifact.step": "steps",
    "artifact.role": "roles",
    "artifact.runtime_profile": "runtimes",
}

ARTIFACT_SUBJECTS = {
    "artifact.pill": {"subject": "pill", "list_subject": "pills"},
    "artifact.ritual": {"subject": "ritual", "list_subject": "rituals"},
    "artifact.board": {"subject": "board", "list_subject": "boards"},
    "artifact.atom": {"subject": "atom", "list_subject": "atoms"},
    "artifact.materialization": {"subject": "materialization", "list_subject": "materializations"},
    "artifact.repository": {"subject": "repository", "list_subject": "repositories"},
    "artifact.review": {"subject": "review", "list_subject": "reviews", "create": False},
    "artifact.inbox_note": {"subject": "inbox-note", "list_subject": "inbox-notes"},
    "artifact.faq": {"subject": "faq-doc", "list_subject": "faq-docs"},
    "artifact.step": {"subject": "step", "list_subject": "steps"},
    "artifact.role": {"subject": "role", "list_subject": "roles"},
    "artifact.runtime_profile": {"subject": "runtime-profile", "list_subject": "runtime-profiles"},
}

# Fields whose value is an effect of a workflow command, not a free edit. The
# value names who writes the field, so the refusal teaches the correct entry
# point instead of only saying no.
_TASK_OWNED_FIELDS = {
    "status": "deskops advance (transition effects) and deskops closeout commit",
    "current_node": "deskops advance",
    "history": "deskops advance and deskops closeout (append-only)",
    "task_type": "deskops add task --task-type (create a new task to change the type)",
    "closeout_evidence": "the task type, and deskops add task --evidence at creation",
}

# Artifacts whose documents are named by hand: their files are not `<id_pattern>.md`.
_FREE_NAMED_ARTIFACTS = {"artifact.inbox_note", "artifact.board", "artifact.ritual", "artifact.review", "artifact.role"}

# Artifacts tracked in the desk's store on creation whatever their surface; ``create_artifact``
# also tracks every other artifact it writes on a tracked surface (``_tracked_surface``).
_TRACKED_ON_CREATE = {"artifact.atom", "artifact.pill", "artifact.materialization"}

# (absolute path, model) -> (text, payload): ``read_doc`` parses a document once per text.
_DOC_PAYLOADS: dict[tuple[str, Any], tuple[str, dict[str, Any]]] = {}

# absolute path -> the source hash of the text ``read_doc`` last read for the document
# last read it (None: not tracked then): the ``expected_source_hash`` of its next update.
_READ_HASHES: dict[str, str | None] = {}

# resolved store path -> (store index signature, {relative path: IndexEntry}).
_INDEX_ENTRIES: dict[str, tuple[str, dict[str, IndexEntry]]] = {}

# resolved store path -> (store index signature, {model name: [base model names]}).
_MODEL_BASES: dict[str, tuple[str, dict[str, list[str]]]] = {}

# (resolved store path, store index signature, model, name) -> projected payload dict.
_INDEXED_PAYLOADS: dict[tuple[str, str, str, str], dict[str, Any]] = {}


def slugify(text: str) -> str:
    slug = ascii_slug(text) or "item"
    return slug[:100].rstrip("-")


@dataclass(slots=True)
class DocumentRecord:
    kind: str
    doc_id: str
    path: Path
    # Tags the edit asked for and the model's own tags took out (edit tags only).
    dropped_tags: list[dict[str, str]] = field(default_factory=list)


@dataclass(slots=True)
class RepoTaskRoute:
    repo_id: str
    repo_root: Path
    task_id: str
    task_path: Path
    board_path: Path
    title: str
    status: str


def desk_root(root: Path) -> Path:
    return root / "desk"


# ---------------------------------------------------------------- workspace
def ensure_workspace(root: Path, seeder: DeskSeeder | None = None) -> None:
    """The desk scaffold: its declared folders (the artifact directories among them), seed files
    and default tag namespaces, whichever are missing. The seeding itself is ops work behind the
    ``DeskSeeder`` protocol (layer D2), injected by the caller (the operations facade in
    production); without a seeder this is a no-op and the caller's desk must already be seeded."""
    if seeder is not None:
        seeder.seed_desk(root)


# ---------------------------------------------------------------- store
@dataclass(frozen=True)
class IndexEntry:
    """What the desk's store records about one tracked document: its model, its name, the
    ``source_hash`` of the text it last indexed, and the file stat at index time."""

    model: str
    name: str
    source_hash: str
    mtime_ns: int = 0
    size: int = -1


def store_path(root: Path) -> Path:
    return root / ".sldb"


def has_store(root: Path) -> bool:
    """Whether the root has an sldb store: a ``.sldb/`` that only holds runtime files
    (graph snapshots, caches) is not one."""
    return store_exists(store_path(root))


def _absolute(root: Path, path: Path | str) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else root / candidate


def relative_path(root: Path, path: Path | str) -> str:
    """``path`` relative to the project root with ``/`` separators, as the store records it."""
    absolute = _absolute(root, path).resolve()
    try:
        return absolute.relative_to(root.resolve()).as_posix()
    except ValueError:
        return absolute.as_posix()


def _model_name(model: Any) -> str:
    return model if isinstance(model, str) else str(getattr(model, "__name__", model))


@contextmanager
def desk_transaction(root: Path, *, defer_reindex: bool = False) -> Iterator[Transaction | None]:
    """``sldb.api.transaction`` over the desk's store, importing its models from the deskops package.

    Nested blocks over the same root join the open one, so a service that writes several
    documents wraps them in one block and a failure anywhere restores them all. A root
    without a store (a desk before ``deskops init``, the desks some tests build) has no
    transaction: the block runs with ``None`` and each write is a plain file write.
    """
    if not has_store(root):
        yield None
        return
    with transaction(store_path(root), pythonpath=package_pythonpath(), defer_reindex=defer_reindex) as tx:
        # Opening the store re-indexes a document edited by hand (sldb's read absorbs it), and
        # that does not move the signature the cached entries are kept under: take them again.
        forget_index(root)
        try:
            yield tx
        finally:
            forget_index(root)


@contextmanager
def desk_read_session(root: Path) -> Iterator[None]:
    """Ensure any ``open_store`` stale sweep within this read command runs at most once."""
    if not has_store(root):
        yield
        return
    with stale_checked_once(store_path(root)):
        yield


def _ensure_index_db(store: Path) -> None:
    index_generation(store)


def _index_signature(root: Path) -> str:
    """The SQLite index generation: moves on every committed write to this store."""
    try:
        return str(index_generation(store_path(root)))
    except (OSError, ValueError):
        return ""


def index_entries(root: Path) -> dict[str, IndexEntry]:
    """Relative path -> index entry of every document the desk's store tracks.

    Read from SQLite in one query (``indexed_entries``): no model is imported and no document
    is extracted. Kept per process while the store generation stays unchanged.
    """
    if not has_store(root):
        return {}
    store = store_path(root)
    _ensure_index_db(store)
    key = str(store.resolve())
    signature = _index_signature(root)
    hit = _INDEX_ENTRIES.get(key)
    if hit is not None and hit[0] == signature:
        return hit[1]
    entries = {
        str(row["path"]): IndexEntry(
            model=str(row["model"]),
            name=str(row["name"]),
            source_hash=str(row["source_hash"]),
            mtime_ns=int(row["mtime_ns"]),
            size=int(row["size"]),
        )
        for row in indexed_entries(store)
    }
    _INDEX_ENTRIES[key] = (signature, entries)
    return entries


def model_bases(root: Path) -> dict[str, list[str]]:
    """Each tracked model's base models, cached per SQLite generation."""
    if not has_store(root):
        return {}
    store = store_path(root)
    _ensure_index_db(store)
    key = str(store.resolve())
    signature = _index_signature(root)
    hit = _MODEL_BASES.get(key)
    if hit is not None and hit[0] == signature:
        return hit[1]
    bases = indexed_model_bases(store)
    _MODEL_BASES[key] = (signature, bases)
    return bases


def forget_index(root: Path) -> None:
    key = str(store_path(root).resolve())
    _INDEX_ENTRIES.pop(key, None)
    _MODEL_BASES.pop(key, None)
    for cache_key in [k for k in _INDEXED_PAYLOADS if k[0] == key]:
        _INDEXED_PAYLOADS.pop(cache_key, None)


def index_entry(root: Path, path: Path | str) -> IndexEntry | None:
    """The store's entry for ``path``, or None when it is not tracked (or there is no store)."""
    return index_entries(root).get(relative_path(root, path))


def _store_root_of(path: Path) -> Path | None:
    """The root whose store may track ``path``: the nearest parent with a store, unless a
    desk without one (``desk/`` and no ``.sldb``) comes first."""
    for parent in path.resolve().parents:
        if has_store(parent):
            return parent
        if (parent / "desk").is_dir():
            return None
    return None


def _note_read(path: Path, text: str | None = None) -> None:
    """Keep the source hash of the text read from ``path`` as the guard baseline.

    The hash is of the bytes actually read, not the store's indexed hash: a document
    edited by hand since the index was built must still take the next deskops edit
    (which writes the payload read from that text), while a change after this read
    moves the file hash away from the baseline and is refused. Untracked documents
    keep ``None`` (no guard)."""
    root = _store_root_of(path)
    entry = index_entry(root, path) if root is not None else None
    if entry is None:
        _READ_HASHES[os.path.abspath(path)] = None
    elif text is not None:
        _READ_HASHES[os.path.abspath(path)] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    else:
        _READ_HASHES[os.path.abspath(path)] = entry.source_hash


def _note_written(root: Path, path: Path) -> None:
    forget_index(root)
    entry = index_entry(root, path)
    _READ_HASHES[os.path.abspath(path)] = entry.source_hash if entry is not None else None


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def conflict_error(root: Path, path: Path | str) -> DomainError:
    """The deskops conflict: the store rewrote the document after deskops read it."""
    return DomainError(
        f"Error: {relative_path(root, path)} changed since deskops read it; nothing was written. Re-run the command."
    )


def update_tracked_doc(tx: Transaction, root: Path, path: Path, entry: IndexEntry, payload: dict[str, Any]) -> None:
    """``Transaction.update`` of the tracked document at ``path``, guarded by the source hash
    deskops read for it (``read_doc``; ``entry.source_hash`` when the caller read it another
    way). A failed guard raises the deskops conflict, and the transaction writes nothing."""
    key = os.path.abspath(path)
    expected = _READ_HASHES.get(key, entry.source_hash)
    try:
        tx.update(relative_path(root, path), payload, expected_source_hash=expected)
    except ConflictError as exc:
        raise conflict_error(root, path) from exc
    _note_written(root, path)


def delete_doc(root: Path, path: Path) -> None:
    """Delete a document: ``Transaction.delete`` when the store tracks it (entry and file),
    else the file alone, recorded so the transaction restores it on failure."""
    with desk_transaction(root) as tx:
        if tx is not None and index_entry(root, path) is not None:
            tx.delete(relative_path(root, path))
        else:
            if tx is not None:
                tx.record(relative_path(root, path))
            if path.exists():
                path.unlink()
    _READ_HASHES.pop(os.path.abspath(path), None)
    forget_index(root)


def untrack_doc(root: Path, ref: Path | str) -> bool:
    """``Transaction.untrack`` by path or document name. A document the store does not
    track, or a root without a store, is left alone (False)."""
    with desk_transaction(root) as tx:
        if tx is None:
            return False
        if isinstance(ref, Path):
            entry = index_entry(root, ref)
            name = entry.name if entry is not None else None
        else:
            name = next((entry.name for entry in index_entries(root).values() if entry.name == ref), None)
        if name is None:
            return False
        tx.untrack(name)
    forget_index(root)
    return True


# ---------------------------------------------------------------- read / write
def atom_subtype_model(model: type[Any], text: str | None = None, payload: dict[str, Any] | None = None) -> type[Any]:
    """The atom type model (``ATOM_TYPE_MODELS``) a document of ``AtomDoc`` really is.

    ``AtomDoc`` is the untyped atom; a document whose front matter (or payload) says
    ``atom_type: atom.adr`` is read and rendered under its type's model, which only adds fields,
    so every reader that asks for ``AtomDoc`` keeps the typed fields. Any other model is returned as is.
    """
    if model is not AtomDoc:
        return model
    name = ""
    if payload is not None:
        name = str(payload.get("atom_type") or "")
    elif text is not None:
        name = str(frontmatter(text).get("atom_type") or "")
    return ATOM_TYPE_MODELS.get(name, model)


def _stat_matches(path: Path, mtime_ns: int, size: int) -> bool:
    if size < 0:
        return False
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return st.st_mtime_ns == mtime_ns and st.st_size == size


def _indexed_doc_payload(path: Path, model: type[Any]) -> dict[str, Any] | None:
    if model is BoardDoc:
        return None
    root = _store_root_of(path)
    if root is None:
        return None
    entry = index_entry(root, path)
    if entry is None or not _stat_matches(path, entry.mtime_ns, entry.size):
        return None
    target = _model_name(model)
    if entry.model != target and target not in model_bases(root).get(entry.model, ()):
        return None
    store = store_path(root)
    store_key = str(store.resolve())
    sig = _index_signature(root)
    cache_key = (store_key, sig, entry.model, entry.name)
    cached = _INDEXED_PAYLOADS.get(cache_key)
    if cached is None:
        row = indexed_payload(store, entry.model, entry.name)
        raw = row.get("payload") if row is not None else None
        if not raw:
            return None
        cached = dict(raw)
        _INDEXED_PAYLOADS[cache_key] = cached
    _READ_HASHES[os.path.abspath(path)] = entry.source_hash
    payload = copy.deepcopy(cached)
    if "id" not in payload:
        payload["id"] = path.stem
    return payload


def _load_task_lenient(by_path: dict[Path, dict[str, Any]], path: Path) -> None:
    """Read one task into `by_path`; a malformed file warns and is skipped, so one bad
    artifact does not abort listing the rest (the caller warns per task the same way)."""
    try:
        by_path[path] = read_doc(path, TaskDoc)
    except Exception as e:
        print(f"Warning: Failed to load task {path}: {e}", file=sys.stderr)


def load_indexed_tasks(root: Path) -> list[tuple[Path, dict[str, Any]]]:
    """All direct tasks under ``desk/tasks`` loaded in one SQLite query when fresh on disk."""
    tasks_dir = desk_root(root) / "tasks"
    if not tasks_dir.exists() or not has_store(root):
        return []
    store = store_path(root)
    _ensure_index_db(store)
    store_key = str(store.resolve())
    sig = _index_signature(root)
    prefix = relative_path(root, tasks_dir) + "/"
    by_path: dict[Path, dict[str, Any]] = {}
    for row in indexed_payloads(store, "TaskDoc"):
        rel = str(row["path"])
        if not rel.startswith(prefix) or "/" in rel[len(prefix) :]:
            continue
        path = (root / rel).resolve()
        if not path.is_file():
            continue
        raw = row.get("payload")
        if raw and _stat_matches(path, int(row["mtime_ns"]), int(row["size"])):
            payload = dict(raw)
            if "id" not in payload:
                payload["id"] = path.stem
            _INDEXED_PAYLOADS[(store_key, sig, str(row["model"]), str(row["name"]))] = copy.deepcopy(payload)
            _READ_HASHES[os.path.abspath(path)] = str(row["source_hash"])
            by_path[path] = payload
        else:
            _load_task_lenient(by_path, path)
    for disk_path in tasks_dir.glob("task-*.md"):
        resolved = disk_path.resolve()
        if resolved not in by_path and resolved.is_file():
            _load_task_lenient(by_path, resolved)
    return sorted(by_path.items(), key=lambda item: item[0])


def read_doc(path: Path, model: type[Any]) -> dict[str, Any]:
    """The model payload of a document, read from the store index when fresh or parsed once per text.

    The parse is kept for the whole process under (path, model) with the text it came
    from, and handed out as a copy: a reader that builds a new ``DeskopsOperations`` per
    request (the UI's server) does not re-parse unchanged documents, and a caller that
    edits the payload it got does not edit the kept one.
    """
    indexed = _indexed_doc_payload(path, model)
    if indexed is not None:
        return indexed
    raw_text = path.read_text(encoding="utf-8")
    _note_read(path, raw_text)
    model = atom_subtype_model(model, text=raw_text)
    key = (os.path.abspath(path), model)
    hit = _DOC_PAYLOADS.get(key)
    if hit is not None and hit[0] == raw_text:
        return copy.deepcopy(hit[1])
    payload = extract_payload(model, raw_text)
    if "id" not in payload:
        payload["id"] = path.stem
    _DOC_PAYLOADS[key] = (raw_text, copy.deepcopy(payload))
    return payload


def write_doc(root: Path, path: Path, model: type[Any], payload: dict[str, Any]) -> None:
    model = atom_subtype_model(model, payload=payload)
    rendered = render_model_markdown(model, payload) + "\n"
    if path.exists():
        existing = path.read_text(encoding="utf-8")
        # A short new value is not proof the model cannot read the file: only
        # refuse when the current text really extracts empty for that field.
        unreadable = set(is_unreadable_by_model(model, existing))
        lost = [field for field in unread_section_fields(model, existing, rendered) if field in unreadable]
        if lost:
            raise ValueError(
                f"Refusing to rewrite {path.name}: its model cannot read "
                f"{', '.join(lost)} from the current file, so writing this payload "
                "would erase that content. The document was not produced by the "
                "model's own renderer; rewrite it through sldb (or fix the model's "
                "template) before editing it here."
            )
        # Headings and frontmatter keys the template never declares are dropped by
        # extraction; refuse when the rewrite would erase one. A heading counts only
        # if re-rendering the file's own payload loses it, so replacing a field that
        # carries a heading (atoms merge) is not refused.
        kept = set((render_model_markdown(model, extract_payload(model, existing)) + "\n").splitlines())
        erased = [line for line in find_structural_noise(model, existing, path.name).undeclared if line not in kept]
        erased += [f"frontmatter key '{key}'" for key in undeclared_frontmatter_keys(model, existing)]
        if erased:
            raise ValueError(
                f"Refusing to rewrite {path.name}: it has content its model "
                f"({model.__name__}) does not declare, and rewriting would erase it: "
                f"{'; '.join(erased)}. Move that content into a declared field "
                "(or remove it) before editing the document here."
            )
    with desk_transaction(root) as tx:
        if tx is None:
            _write_text(path, rendered)
            return
        entry = index_entry(root, path)
        if entry is None:
            tx.write_file(relative_path(root, path), rendered.encode("utf-8"))
            return
        update_tracked_doc(tx, root, path, entry, payload)


def write_new_doc(root: Path, path: Path, model: type[Any], payload: dict[str, Any]) -> None:
    """A new document the store does not track yet, as a file the desk's transaction restores
    on failure (``write_file``); ``track_created_document`` tracks it when its kind is tracked."""
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite existing document: {path}")
    rendered = render_model_markdown(model, payload) + "\n"
    with desk_transaction(root) as tx:
        if tx is None:
            _write_text(path, rendered)
        else:
            tx.write_file(relative_path(root, path), rendered.encode("utf-8"))


def create_doc(root: Path, path: Path, model: type[Any], payload: dict[str, Any], name: str) -> None:
    """A new tracked document: ``Transaction.create`` renders it under its registered model
    and tracks it in one step. Without a store, the file alone."""
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite existing document: {path}")
    with desk_transaction(root) as tx:
        if tx is None:
            _write_text(path, render_model_markdown(model, payload) + "\n")
            return
        tx.create(_model_name(model), name, payload, relative_path(root, path))
    _note_written(root, path)


def remove_created_file(path: Path) -> None:
    if path.exists():
        path.unlink()


def track_created_document(root: Path, model: type[Any], path: Path, doc_id: str) -> None:
    """``Transaction.track`` of a document deskops just wrote, if the root has a store."""
    with desk_transaction(root) as tx:
        if tx is not None:
            tx.track(relative_path(root, path), _model_name(model), doc_id)
    _note_written(root, path)


def track_created_artifact(root: Path, artifact_id: str, model: type[Any], path: Path, doc_id: str) -> None:
    if artifact_id not in _TRACKED_ON_CREATE:
        return
    track_created_document(root, model, path, doc_id)


# ---------------------------------------------------------------- values


def merge_unique(*values: list[str]) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for value_list in values:
        for value in value_list:
            item = str(value)
            if item in seen:
                continue
            seen.add(item)
            merged.append(item)
    return merged


def _parse_field_value(model: type[Any], field_name: str, raw_value: str) -> Any:
    """Parse `edit` input as JSON/YAML, but keep text fields as the literal text.

    YAML folds the line breaks of multi-line text and reads `**bold` as an alias,
    so a text field (`str` or `str | None`) takes the raw value as written. A JSON
    string literal (`"..."`) is still decoded, for callers that quote their text.
    """
    annotation = model.model_fields[field_name].annotation
    if annotation in (str, str | None):
        if raw_value.startswith('"'):
            try:
                decoded = json.loads(raw_value)
            except ValueError:
                return raw_value
            if isinstance(decoded, str):
                return decoded
        return raw_value
    return parse_data_value(raw_value)


@cache
def template_placeholders(model: type[Any]) -> dict[str, str]:
    """The placeholder paragraph of each field in ``model``'s template, by field name.

    A placeholder is the literal italic paragraph the template writes right before a field's
    marker (``_Outline the expected implementation route or affected surface._`` before
    ``⸢rev•implementation_path⸥``). sldb reads it as a paragraph anchor: render always writes it
    and extract consumes it, so it is never part of the field. The template is the only source.
    """
    from sldb.api import template_anchors

    return {
        name: text
        for name, text in template_anchors(model).items()
        if len(text) > 2 and text[0] in "_*" and text[-1] == text[0]
    }


def _paragraph_text(node: Any) -> str:
    return "".join(child.content for child in node.children).strip()


def strip_template_placeholders(model: type[Any], field_name: str, value: Any) -> Any:
    """``value`` without the paragraphs that are exactly the template's placeholder of the field.

    Only a text field (``str`` or ``str | None``) is normalized. A top-level paragraph whose
    whole text is the placeholder is dropped, with the blank lines after it; a value that is
    only the placeholder becomes ``""``. The phrase inside a longer paragraph, a quote, a list
    or a code block is content and stays. Written as is, the placeholder would be rendered
    after the template's own anchor and read back as content, one more copy per edit.
    """
    if model.model_fields[field_name].annotation not in (str, str | None) or not isinstance(value, str):
        return value
    placeholder = template_placeholders(model).get(field_name)
    if not placeholder or placeholder not in value:
        return value
    dropped = [
        node.map
        for node in split_markdown_nodes(value)
        if node.type == "paragraph" and node.map and _paragraph_text(node) == placeholder
    ]
    if not dropped:
        return value
    lines = value.split("\n")
    drop: set[int] = set()
    for start, end in dropped:
        drop.update(range(start, end))
        while end < len(lines) and not lines[end].strip():
            drop.add(end)
            end += 1
    return "\n".join(line for index, line in enumerate(lines) if index not in drop).strip("\n")


# ---------------------------------------------------------------- paths and selectors
def artifact_path(root: Path, artifact_id: str, doc_id: str) -> Path:
    return desk_root(root) / ARTIFACT_PATHS[artifact_id] / f"{doc_id}.md"


def artifact_glob_pattern(artifact_id: str) -> str:
    if artifact_id in _FREE_NAMED_ARTIFACTS:
        return "*.md"
    id_pattern = str(getattr(ARTIFACT_MODELS[artifact_id], "__artifact__", {})["id_pattern"])
    return id_pattern.replace("{slug}", "*") + ".md"


def atom_folder_axis(root: Path) -> str | None:
    """Return the configured folder axis namespace for atoms, or None (flat)."""
    axis = DeskConfig.load(desk_root(root)).atom_folder_axis
    if axis is None:
        return None
    axis = str(axis).strip()
    if not axis:
        return None
    # The namespaces live in the store; without one nothing is checked (as every tag check).
    namespaces = load_namespaces(root)
    if namespaces and axis not in namespaces:
        raise ValueError(
            f"Configured atom_folder_axis '{axis}' is not a registered atom tag namespace. "
            "Register it with 'deskops atoms add-namespace' or fix desk/config.json."
        )
    return axis


def atom_doc_path(root: Path, atom_id: str, tags: list[str]) -> Path:
    base = desk_root(root) / "atoms"
    axis = atom_folder_axis(root)
    if axis is not None:
        value = folder_axis_value(tags, axis)
        if value is not None:
            return base / axis_folder(value) / f"{atom_id}.md"
    return base / f"{atom_id}.md"


# Desk folders the store does not track (CC35b-a3): the include of
# ``deskops/data/desk_declaration.yaml`` declares neither, so their documents resolve on disk.
_UNTRACKED_DESK_FOLDERS = ("drawer", "issues")


def _tracked_surface(root: Path, directory: Path) -> bool:
    """Whether documents under ``directory`` resolve through the store: the root has one and
    the directory is not one of the desk folders it leaves untracked."""
    if not has_store(root):
        return False
    try:
        relative = directory.resolve().relative_to(desk_root(root).resolve())
    except ValueError:
        return True
    return not (relative.parts and relative.parts[0] in _UNTRACKED_DESK_FOLDERS)


def _in_directory(rel_path: str, base_prefix: str, recursive: bool) -> str | None:
    if not rel_path.startswith(base_prefix):
        return None
    tail = rel_path[len(base_prefix) :]
    if not tail or (not recursive and "/" in tail):
        return None
    return tail.rsplit("/", 1)[-1]


def _pick_indexed_match(root: Path, matches: list[Path], exact: list[Path], selector: str, what: str) -> Path | None:
    chosen = exact if exact else matches
    if not chosen:
        return None
    if len(chosen) == 1:
        return chosen[0]
    raise ValueError(f"Ambiguous {what} selector '{selector}': {relative_candidates(desk_root(root), chosen)}")


def _entry_matches_model(entry: IndexEntry, model: str | None, bases: dict[str, list[str]]) -> bool:
    return model is None or entry.model == model or model in bases.get(entry.model, ())


def _collect_indexed_matches(
    root: Path,
    entries: dict[str, IndexEntry],
    *,
    base_prefix: str,
    stem: str,
    pattern: str,
    recursive: bool,
    model: str | None,
    bases: dict[str, list[str]],
) -> tuple[list[Path], list[Path], list[Path]]:
    """(exact-by-name, by-name, by-file) indexed paths matching ``stem`` under the prefix."""
    by_name_exact: list[Path] = []
    by_name_matches: list[Path] = []
    by_file_matches: list[Path] = []
    for rel_path, entry in sorted(entries.items()):
        filename = _in_directory(rel_path, base_prefix, recursive)
        if filename is None:
            continue
        if fnmatch.fnmatch(filename, pattern) and _entry_matches_model(entry, model, bases):
            if entry.name == stem:
                by_name_exact.append(root / rel_path)
                by_name_matches.append(root / rel_path)
            elif entry.name.startswith(stem):
                by_name_matches.append(root / rel_path)
        if rel_path.endswith(".md") and filename[:-3].startswith(stem):
            by_file_matches.append(root / rel_path)
    return by_name_exact, by_name_matches, by_file_matches


def resolve_document(
    root: Path,
    directory: Path,
    selector: str,
    what: str,
    *,
    pattern: str = "*.md",
    recursive: bool = True,
    model: str | None = None,
) -> Path:
    """The document ``selector`` names under ``directory`` (``pattern``; ``recursive`` reaches subfolders).

    A tracked surface queries ``index_entries`` and ``model_bases`` directly: first by
    name (where an exact name wins over the unique prefix match), then, only if that found
    nothing, by file name (``<selector>*.md``), which keeps the files whose name differs
    from their document's (``desk/rituals/execution.md`` is ``ritual-execution``). Zero
    matches raise ``FileNotFoundError``, several ``ValueError``.
    """
    if not selector or not str(selector).strip():
        raise ValueError(f"Empty or whitespace-only selector provided for {what}")
    if not _tracked_surface(root, directory):
        # CC35b-a3: untracked surface, resolved on disk
        return resolve_selector(desk_root(root), [directory], selector, pattern, what, recursive=recursive)
    stem = selector_stem(desk_root(root), selector)
    base_prefix = relative_path(root, directory) + "/"
    bases = model_bases(root) if model is not None else {}
    by_name_exact, by_name_matches, by_file_matches = _collect_indexed_matches(
        root,
        index_entries(root),
        base_prefix=base_prefix,
        stem=stem,
        pattern=pattern,
        recursive=recursive,
        model=model,
        bases=bases,
    )
    for matches, exact in ((by_name_matches, by_name_exact), (by_file_matches, [])):
        found = _pick_indexed_match(root, matches, exact, selector, what)
        if found is not None:
            return found
    raise FileNotFoundError(not_found_message(what, selector))

def resolve_glob(root: Path, directory: Path, doc_id: str) -> Path:
    return resolve_document(root, directory, doc_id, "task", recursive=False)


def resolve_artifact_selector_multi(root: Path, artifact_id: str, directories: list[Path], selector: str) -> Path:
    """``resolve_artifact_selector`` over several directories, in order: the first that
    names the selector wins (a review resolves by its id, the name the store tracks it by)."""
    for directory in directories:
        try:
            return resolve_artifact_selector(root, artifact_id, directory, selector)
        except FileNotFoundError:
            continue
    raise FileNotFoundError(not_found_message(artifact_id, selector))


def resolve_artifact_selector(root: Path, artifact_id: str, directory: Path, selector: str) -> Path:
    try:
        return resolve_document(root, directory, selector, artifact_id, pattern=artifact_glob_pattern(artifact_id))
    except FileNotFoundError:
        if artifact_id != "artifact.task" or not _tracked_surface(root, directory):
            raise
    # Tasks written before the `task-*` naming are still tracked: every task type extends
    # TaskDoc, so its model family names them whatever their file is called.
    return resolve_document(root, directory, selector, artifact_id, model="TaskDoc")


def resolve_ritual_selector(root: Path, selector: str) -> Path:
    directory = desk_root(root) / ARTIFACT_PATHS["artifact.ritual"]
    return resolve_artifact_selector(root, "artifact.ritual", directory, selector)


def _resolve_board_by_id(root: Path, selector: str) -> Path:
    """The board whose frontmatter ``id`` the selector names (exact, then unique prefix).

    The seeded board lives in ``desk/tasks/Board.md`` with ``id: board-001``: the store
    indexes it by its file stem (``Board``), so neither resolution path sees the id an
    operator actually quotes. The board files are ``Board.md`` and ``board-*.md``.
    """
    stem = selector_stem(desk_root(root), selector)
    tasks_dir = desk_root(root) / "tasks"
    candidates = [tasks_dir / "Board.md", *sorted(tasks_dir.glob("board-*.md"))]
    by_id: list[tuple[str, Path]] = []
    for path in dict.fromkeys(candidates):
        if not path.is_file():
            continue
        try:
            doc_id = str(read_doc(path, BoardDoc).get("id") or "")
        except Exception:  # noqa: BLE001 - a board the model cannot read cannot be named by id
            continue
        if doc_id:
            by_id.append((doc_id, path))
    exact = [path for doc_id, path in by_id if doc_id == stem]
    prefix = [path for doc_id, path in by_id if doc_id.startswith(stem)]
    for matches in (exact, prefix):
        if len(matches) == 1:
            return matches[0]
        if matches:
            raise ValueError(f"Ambiguous board selector '{selector}': {relative_candidates(desk_root(root), matches)}")
    raise FileNotFoundError(not_found_message("artifact.board", selector))


def editable_artifact(root: Path, subject: str, selector: str) -> tuple[type[Any], Path, str]:
    """The model, file and kind of the document `deskops edit <subject> <selector>` names."""
    if subject == "task":
        try:
            path = resolve_artifact_selector(root, "artifact.task", desk_root(root) / "tasks", selector)
        except FileNotFoundError:
            # Drawer candidates are tasks too; an active task with the same
            # selector wins because it resolved before this fallback.
            path = resolve_artifact_selector(root, "artifact.task", desk_root(root) / "drawer" / "tasks", selector)
        return TaskDoc, path, "task"
    artifact_subjects = {meta["subject"]: artifact_id for artifact_id, meta in ARTIFACT_SUBJECTS.items()}
    if subject not in artifact_subjects:
        raise ValueError(f"Unsupported edit subject: {subject}")
    artifact_id = artifact_subjects[subject]
    model = ARTIFACT_MODELS[artifact_id]
    if artifact_id == "artifact.ritual":
        return model, resolve_ritual_selector(root, selector), subject
    directories = [desk_root(root) / ARTIFACT_PATHS[artifact_id]]
    if artifact_id == "artifact.pill":
        directories.append(desk_root(root) / "drawer" / "pills")
    try:
        path = resolve_artifact_selector_multi(root, artifact_id, directories, selector)
    except FileNotFoundError:
        if artifact_id != "artifact.board":
            raise
        path = _resolve_board_by_id(root, selector)
    if artifact_id == "artifact.atom":
        model = atom_subtype_model(model, text=path.read_text(encoding="utf-8"))
    return model, path, subject


# ---------------------------------------------------------------- tasks
def resolve_task_path(root: Path, task_id: str) -> Path:
    """The file a task id, unique prefix or file name names under ``desk/tasks``."""
    return resolve_glob(root, desk_root(root) / "tasks", task_id)


_EFFECTIVE_LIST_FIELDS = (
    ("effective_references", "references"),
    ("effective_pills", "pills"),
    ("effective_tags", "tags"),
    ("effective_atoms", "atoms"),
)


def _raw_task_payload(
    root: Path,
    task_id: str,
    *,
    path: Path | None,
    raw_payload: dict[str, Any] | None,
    raw_by_id: dict[str, tuple[Path, dict[str, Any]]] | None,
) -> dict[str, Any]:
    if raw_payload is None and raw_by_id is not None and task_id in raw_by_id:
        _path, raw_payload = raw_by_id[task_id]
    if raw_payload is None:
        resolved = Path(path) if path is not None else resolve_task_path(root, task_id)
        raw_payload = read_doc(resolved, TaskDoc)
    return raw_payload


def _parent_done_when(inherited_payloads: list[dict[str, Any]]) -> str:
    for parent in inherited_payloads:
        value = str(parent.get("effective_done_when") or parent.get("done_when") or "")
        if value:
            return value
    return ""


def _apply_effective_fields(payload: dict[str, Any], inherited_payloads: list[dict[str, Any]]) -> dict[str, Any]:
    for effective, plain in _EFFECTIVE_LIST_FIELDS:
        payload[effective] = merge_unique(
            *[parent.get(effective, parent.get(plain, [])) for parent in inherited_payloads],
            payload.get(plain, []),
        )
    if payload.get("inherit_acceptance_context"):
        payload["effective_validation"] = merge_unique(
            *[parent.get("effective_validation", parent.get("validation", [])) for parent in inherited_payloads],
            payload.get("validation", []),
        )
        payload["effective_done_when"] = str(payload.get("done_when") or _parent_done_when(inherited_payloads))
    else:
        payload["effective_validation"] = coerce_list(payload.get("validation") or [])
        payload["effective_done_when"] = str(payload.get("done_when") or "")
    return payload


def resolve_task_payload(
    root: Path,
    task_id: str,
    stack: tuple[str, ...] = (),
    *,
    path: Path | None = None,
    cache: dict[str, dict[str, Any]] | None = None,
    raw_payload: dict[str, Any] | None = None,
    raw_by_id: dict[str, tuple[Path, dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """The normalized payload of a task with its inherited context (``effective_*``).

    ``path`` / ``raw_payload`` skip resolving ``task_id`` or re-reading the document again;
    ``raw_by_id`` lets a batch reader resolve ``inherits_from`` from preloaded task payloads;
    ``cache`` keeps one resolved payload per task id for a read-only pass.
    """
    if task_id in stack:
        chain = " -> ".join([*stack, task_id])
        raise ValueError(f"Task inheritance cycle detected: {chain}")
    if cache is not None and task_id in cache:
        return copy.deepcopy(cache[task_id])
    raw = _raw_task_payload(root, task_id, path=path, raw_payload=raw_payload, raw_by_id=raw_by_id)
    payload = compile_task_spec(raw, entry_node="").task_payload
    inherited_ids = coerce_list(payload.get("inherits_from") or [])
    inherited_payloads = [
        resolve_task_payload(root, parent_id, (*stack, task_id), cache=cache, raw_by_id=raw_by_id)
        for parent_id in inherited_ids
    ]
    payload = _apply_effective_fields(payload, inherited_payloads)
    if cache is not None:
        cache[task_id] = copy.deepcopy(payload)
    return payload


def _payload_list(payload: dict[str, Any], *keys: str) -> list[Any]:
    """First truthy value among ``keys`` as a list, else ``[]`` (``payload.get(a) or payload.get(b) or []``)."""
    for key in keys:
        value = payload.get(key)
        if value:
            return list(value)
    return []


def hydrate_task(payload: dict[str, Any]) -> Task:
    return Task(
        id=payload["id"],
        title=payload["title"],
        status=payload["status"],
        summary=payload["goal"],
        tags=_payload_list(payload, "tags"),
        current_node=payload.get("current_node", ""),
        history=_payload_list(payload, "history"),
        goal=payload.get("goal", ""),
        scope=payload.get("scope", ""),
        references=_payload_list(payload, "references"),
        depends_on=_payload_list(payload, "depends_on"),
        pills=_payload_list(payload, "pills"),
        files=_payload_list(payload, "files"),
        implementation_path=payload.get("implementation_path", ""),
        validation=_payload_list(payload, "validation"),
        done_when=payload.get("done_when", ""),
        task_type=payload.get("task_type", ""),
        inherits_from=_payload_list(payload, "inherits_from"),
        inherit_acceptance_context=bool(payload.get("inherit_acceptance_context")),
        atoms=_payload_list(payload, "atoms"),
        from_drawer=payload.get("from_drawer") or "",
        pointers=_payload_list(payload, "pointers"),
        closeout_evidence=_payload_list(payload, "closeout_evidence"),
        effective_references=_payload_list(payload, "effective_references", "references"),
        effective_pills=_payload_list(payload, "effective_pills", "pills"),
        effective_tags=_payload_list(payload, "effective_tags", "tags"),
        effective_atoms=_payload_list(payload, "effective_atoms", "atoms"),
        effective_validation=_payload_list(payload, "effective_validation", "validation"),
        effective_done_when=payload.get("effective_done_when", payload.get("done_when", "")),
    )

def load_task(root: Path, task_id: str) -> Task:
    return hydrate_task(resolve_task_payload(root, task_id))


# ---------------------------------------------------------------- artifacts
def list_artifacts(root: Path, artifact_id: str) -> list[dict[str, Any]]:
    model = ARTIFACT_MODELS[artifact_id]
    directory = desk_root(root) / ARTIFACT_PATHS[artifact_id]
    if not directory.exists():
        if not desk_root(root).exists():
            raise FileNotFoundError(f"Desk root not found at {desk_root(root)}. Run 'deskops init' to initialize.")
        return []
    pattern = artifact_glob_pattern(artifact_id)
    results = []
    for path in sorted(directory.rglob(pattern)):
        try:
            results.append(read_doc(path, model))
        except Exception as e:
            print(f"Warning: Failed to load artifact {path}: {e}", file=sys.stderr)
    return results


def show_artifact(root: Path, artifact_id: str, doc_id: str) -> dict[str, Any]:
    if not doc_id:
        raise ValueError(f"No {artifact_id} ID provided")
    model = ARTIFACT_MODELS[artifact_id]
    directories = [desk_root(root) / ARTIFACT_PATHS[artifact_id]]
    if artifact_id == "artifact.pill":
        directories.append(desk_root(root) / "drawer" / "pills")
    return read_doc(resolve_artifact_selector_multi(root, artifact_id, directories, doc_id), model)


def create_artifact(
    root: Path, artifact_id: str, raw_payload: dict[str, Any], seeder: DeskSeeder | None = None
) -> DocumentRecord:
    ensure_workspace(root, seeder)
    model = ARTIFACT_MODELS[artifact_id]
    if artifact_id == "artifact.atom" and raw_payload.get("atom_type"):
        atom_type = str(raw_payload["atom_type"])
        if atom_type not in ATOM_TYPE_MODELS:
            raise ValueError(f"Unknown atom type '{atom_type}'. Known: {', '.join(sorted(ATOM_TYPE_MODELS))}.")
        model = ATOM_TYPE_MODELS[atom_type]
    compiled = compile_artifact_spec(artifact_id, raw_payload, model_fields=model.model_fields.keys(), model=model)
    validated(model, compiled.artifact_payload)
    doc_id = compiled.artifact_payload["id"]
    if artifact_id == "artifact.atom":
        tags = list(compiled.artifact_payload.get("tags") or [])
        path = atom_doc_path(root, doc_id, tags)
    else:
        path = artifact_path(root, artifact_id, doc_id)
    # Every artifact `add` writes on a tracked surface is tracked as it is created: since CC35b
    # the selectors of `show`/`edit` resolve those surfaces through the store only, so a
    # document `add` left untracked could not be shown or edited until `desk update --apply`.
    if artifact_id in _TRACKED_ON_CREATE or _tracked_surface(root, path.parent):
        create_doc(root, path, model, compiled.artifact_payload, doc_id)
    else:
        write_new_doc(root, path, model, compiled.artifact_payload)
    return DocumentRecord(kind=artifact_id.split(".")[-1], doc_id=doc_id, path=path)


def edit_artifact_field(root: Path, subject: str, selector: str, field: str, raw_value: str) -> DocumentRecord:
    # No ``ensure_workspace(root)``: an edit touches only the field it names, so it does not
    # seed the desk (that recreated desk/lifecycle/*.md files nobody asked for).
    model, path, kind = editable_artifact(root, subject, selector)
    field_name = field.replace("-", "_")
    if field_name not in model.model_fields:
        raise ValueError(f"Unknown field '{field_name}' for {subject}")
    if field_name == "id":
        raise ValueError("Cannot edit immutable field 'id'")
    if subject == "task" and field_name in _TASK_OWNED_FIELDS:
        raise ValueError(
            f"{field_name} is not editable with edit task; it is written by {_TASK_OWNED_FIELDS[field_name]}."
        )
    if subject == "review" and field_name in {"verdict", "reason", "disposed_at", "disposed_by"}:
        raise ValueError("verdict is written by deskops review dispose (GC03); a new review is a new document")
    payload = read_doc(path, model)
    value = strip_template_placeholders(model, field_name, _parse_field_value(model, field_name, raw_value))
    payload[field_name] = value
    dropped: list[dict[str, str]] = []
    if field_name == "tags" and isinstance(value, list):
        dropped = dropped_tags(value, model)
    with desk_transaction(root):
        write_doc(root, path, model, payload)
    return DocumentRecord(
        kind=kind, doc_id=str(payload.get("id", path.stem)), path=path, dropped_tags=dropped
    )


def _legacy_board_task_paths(root: Path, tasks_dir: Path, board: Path) -> list[Path]:
    """Task files named by the legacy `BoardDoc.tasks`, in its order; missing names drop out."""
    if not board.is_file():
        return []
    try:
        legacy = read_doc(board, BoardDoc).get("tasks") or []
    except Exception:
        return []
    paths: list[Path] = []
    for ref in legacy:
        text = str(ref)
        candidates = [root / text, tasks_dir / Path(text).name]
        if not text.endswith(".md"):
            candidates.append(tasks_dir / f"{Path(text).name}.md")
        first = next((candidate for candidate in candidates if candidate.is_file()), None)
        if first is not None:
            paths.append(first)
    return paths


def board_task_refs(root: Path, board_path: Path | None = None) -> list[str]:
    """The routed task references, computed from the store's task files under `desk/tasks/`.

    The Board document no longer maintains this list: a task routes by existing as a `TaskDoc`
    there. The legacy `BoardDoc.tasks` order of the survivors is kept first (an existing desk
    keeps its order, and a stale entry naming a deleted file drops out); task files the legacy
    list never named follow in path order. References are repo-relative posix paths.
    """
    root = Path(root)
    tasks_dir = desk_root(root) / "tasks"
    refs: list[str] = []
    seen: set[Path] = set()

    def _add(path: Path) -> None:
        resolved = path.resolve()
        if resolved in seen or resolved.name == "Board.md" or resolved.name.startswith("board-"):
            return
        if resolved.suffix != ".md" or not resolved.is_relative_to(tasks_dir.resolve()) or not resolved.is_file():
            return
        seen.add(resolved)
        try:
            refs.append(resolved.relative_to(root.resolve()).as_posix())
        except ValueError:
            refs.append(resolved.as_posix())

    board = board_path or (tasks_dir / "Board.md")
    for path in _legacy_board_task_paths(root, tasks_dir, board):
        _add(path)
    if tasks_dir.is_dir():
        for path in sorted(tasks_dir.glob("task-*.md")):
            _add(path)
    return refs


# ---------------------------------------------------------------- registry
def registered_repositories(root: Path) -> list[dict[str, Any]]:
    """The repositories of ``desk/registry/repo-*.md``: the documents the store tracks there
    (from SQLite ``index_entries``), or the files on disk in a desk without a store."""
    registry_dir = desk_root(root) / "registry"
    if not registry_dir.exists():
        return []
    if has_store(root):
        base_prefix = relative_path(root, registry_dir) + "/"
        paths = [
            root / rel_path
            for rel_path in sorted(index_entries(root))
            if rel_path.startswith(base_prefix)
            and "/" not in rel_path[len(base_prefix) :]
            and fnmatch.fnmatch(rel_path[len(base_prefix) :], "repo-*.md")
        ]
    else:
        # CC35b-a3: untracked surface, resolved on disk
        paths = sorted(registry_dir.glob("repo-*.md"))
    repositories = []
    for path in paths:
        try:
            repositories.append(read_doc(path, RepositoryDoc))
        except Exception as e:
            print(f"Warning: Failed to load repository {path}: {e}", file=sys.stderr)
            continue
    return repositories


def repository_root(root: Path, repository: dict[str, Any]) -> Path | None:
    """The registered repository's root, resolved by name through sldb when its path is absent here.

    The recorded ``path``: ``~`` expanded, a relative path against ``root`` (the repo
    that holds ``desk/registry``), the same resolution as every registry reader, when it
    exists on this machine. Otherwise the repository's name — its identity, equal on
    every machine — resolved through sldb (this store's links, then the machine's
    catalog). None when neither answers: a registry entry without a path must not
    crash the listing nor be silently replaced by this repo's own root.
    """
    from deskops.core.identity import repo_root_by_name, resolve_registered_root

    stored = repository.get("path")
    resolved = resolve_registered_root(root, str(stored)) if stored else None
    if resolved is not None and resolved.is_dir():
        return resolved
    repo_id = str(repository.get("id") or "")
    if repo_id:
        store = root / ".sldb"
        by_name = repo_root_by_name(repo_id, store if store.is_dir() else None)
        if by_name is not None:
            return by_name
    return resolved


def _resolve_repo_board_task_path(repo_root: Path, task_ref: str) -> Path | None:
    tasks_root = (repo_root / "desk" / "tasks").resolve()
    task_path = Path(task_ref)
    if not task_path.is_absolute():
        task_path = repo_root / task_path
    task_path = task_path.resolve()
    try:
        task_path.relative_to(tasks_root)
    except ValueError:
        return None
    if not task_path.name.startswith("task-") or task_path.suffix != ".md":
        return None
    if not task_path.is_file():
        return None
    return task_path


def _task_route_summary(task_path: Path) -> dict[str, str]:
    text = task_path.read_text(encoding="utf-8")
    payload = frontmatter(text)
    title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), task_path.stem)
    legacy_status = next(
        (line.split(":", 1)[1].strip() for line in text.splitlines() if line.startswith("Status:")), "unknown"
    )
    task_id = str(payload.get("id") or task_path.stem)
    if not task_id.startswith("task-"):
        raise ValueError(f"Routed task id must start with 'task-': {task_id}")
    return {
        "id": task_id,
        "status": str(payload.get("status") or legacy_status),
        "title": title,
    }


def list_repo_task_routes(root: Path) -> list[RepoTaskRoute]:
    routes: list[RepoTaskRoute] = []
    for repository in registered_repositories(root):
        repo_id = str(repository.get("id") or "")
        repo_root = repository_root(root, repository)
        if repo_root is None:
            print(
                f"Warning: skipping repository '{repo_id or '(no id)'}' in list tasks --include-repos: "
                "it has no path in the registry and sldb does not know it by name on this machine.",
                file=sys.stderr,
            )
            continue
        board_path = repo_root / "desk" / "tasks" / "Board.md"
        if not board_path.exists():
            continue
        try:
            read_doc(board_path, BoardDoc)  # validar que el Board lee antes de computar sus tareas
        except Exception:
            continue
        for task_ref in board_task_refs(repo_root, board_path):
            task_path = _resolve_repo_board_task_path(repo_root, str(task_ref))
            if task_path is None:
                continue
            try:
                summary = _task_route_summary(task_path)
            except (OSError, UnicodeDecodeError, ValueError):
                continue
            routes.append(
                RepoTaskRoute(
                    repo_id=repo_id,
                    repo_root=repo_root,
                    task_id=summary["id"],
                    task_path=task_path,
                    board_path=board_path,
                    title=summary["title"],
                    status=summary["status"],
                )
            )
    return routes
