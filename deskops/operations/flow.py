"""R4 flow operations: task creation and advance, generic field edit, pills."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from sldb.api import edges_from, indexed_documents, take_transition, transaction

from .. import models
from ..documents import address, create, is_task_model, model_type, read, resolve, task_models, update_field
from ..models._tags import dropped_tags
from ..models.task_types import validate_task_draft
from ._comun import _create_doc, _delete_doc, _has_store, _record_retirement, _store_tx, _validated
from .interface import (
    OperationError,
    StaleVersion,
    _finding_text,
    _namespace_hint,
    _operation,
    _slug,
    _store,
    _summary,
    _task_row,
)

_LIFECYCLE_FIELDS = frozenset({"status", "current_node", "history", "task_type"})

_SUBJECT_MODELS = {
    "task": tuple(("TaskDoc", "__task__")),
    "pill": ("PillDoc",),
    "board": ("BoardDoc",),
    "ritual": ("RitualDoc",),
    "review": ("ReviewDoc",),
    "atom": ("AtomDoc", "AtomAdrDoc", "ProtoAtomDoc", "CrossroadDoc"),
    "adr": ("AtomAdrDoc",),
    "materialization": ("MaterializationContractDoc",),
    "role": ("RoleDoc",),
    "runtime-profile": ("RuntimeProfileDoc",),
    "repo": ("RepositoryDoc",),
    "repository": ("RepositoryDoc",),
    "step": ("StepDoc",),
    "faq-doc": ("DeskFAQDoc",),
    "inbox-note": ("InboxNoteDoc",),
    "run": ("RunDoc",),
}


def _subject_row(root: str, subject: str, selector: str) -> dict[str, str]:
    subjects = {
        "task": ("__task__",),
        "tasks": ("__task__",),
        "pill": ("PillDoc",),
        "pills": ("PillDoc",),
        "board": ("BoardDoc",),
        "boards": ("BoardDoc",),
        "review": ("ReviewDoc",),
        "reviews": ("ReviewDoc",),
        "atom": ("AtomAdrDoc", "AtomDoc", "ProtoAtomDoc", "CrossroadDoc"),
        "atoms": ("AtomAdrDoc", "AtomDoc", "ProtoAtomDoc", "CrossroadDoc"),
        "adr": ("AtomAdrDoc",),
        "adrs": ("AtomAdrDoc",),
        "ritual": ("RitualDoc",),
        "rituals": ("RitualDoc",),
        "step": ("StepDoc",),
        "steps": ("StepDoc",),
        "role": ("RoleDoc",),
        "roles": ("RoleDoc",),
        "runtime-profile": ("RuntimeProfileDoc",),
        "runtime-profiles": ("RuntimeProfileDoc",),
        "repository": ("RepositoryDoc",),
        "repositories": ("RepositoryDoc",),
        "materialization": ("MaterializationContractDoc",),
        "materializations": ("MaterializationContractDoc",),
        "inbox-note": ("InboxNoteDoc",),
        "inbox-notes": ("InboxNoteDoc",),
        "run": ("RunDoc",),
        "runs": ("RunDoc",),
    }
    models_for = subjects.get(subject.strip().lower())
    if models_for is None:
        raise OperationError(f"unknown document subject {subject!r}", fix="list tasks")
    if models_for == ("__task__",):
        return _task_row(root, selector)
    try:
        row = resolve(root, selector)
    except LookupError as exc:
        raise OperationError(str(exc)) from exc
    if row["model"] not in models_for:
        raise OperationError(f"{selector!r} is a {row['model']}, not a {subject}")
    return row


def _parse_value(root: str, model_name: str, field: str, raw: str) -> Any:
    model = model_type(root, model_name)
    fields = getattr(model, "model_fields", {})
    if field not in fields:
        raise OperationError(f"{model_name} has no field {field!r}")
    annotation = fields[field].annotation
    text = raw.strip()
    if annotation is str or annotation == "str":
        return raw
    if text.startswith(("[", "{", '"')) or text in ("true", "false", "null") or re.fullmatch(r"-?\d+", text):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    return raw


def _require_dependencies(root: str, ids: Any) -> None:
    """N7: every ``depends_on`` id names a task in the store when it is written. A dependency that
    disappears later was closed and pruned, and the activation rule rightly counts it as closed."""
    wanted = [str(item) for item in ids or []]
    if not wanted:
        return
    tasks = {row["name"] for row in indexed_documents(_store(root)) if is_task_model(root, row["model"])}
    missing = [item for item in wanted if item.split(":")[-1] not in tasks]
    if missing:
        raise OperationError(f"depends_on names tasks that do not exist: {', '.join(missing)}", fix="list tasks")


@_operation(writes=True, cli=("edit",))
def edit_document(subject: str, selector: str, field: str, value: str, *, root: str = ".") -> dict[str, Any]:
    """Edit one field of a document, validating the value against its type."""
    row = _subject_row(root, subject, selector)
    if is_task_model(root, row["model"]) and field in _LIFECYCLE_FIELDS:
        raise OperationError(
            f"edit {subject} cannot change lifecycle field {field!r}; only advance and closeout change it",
            fix=f"next {selector}",
        )
    parsed = _parse_value(root, row["model"], field, value)
    if field == "depends_on" and is_task_model(root, row["model"]):
        _require_dependencies(root, parsed)
    dropped: list[dict[str, str]] = []
    if field == "tags" and isinstance(parsed, list):
        dropped = dropped_tags(parsed, model_type(root, row["model"]))
    try:
        update_field(root, address(row["model"], row["name"]), field, parsed)
    except Exception as exc:  # noqa: BLE001
        message = _namespace_hint(exc)
        raise OperationError(message) from exc
    return {
        "document": row["name"],
        "model": row["model"],
        "field": field,
        "updated": True,
        "dropped_tags": dropped,
    }


@_operation(writes=True, cli=("add", "pill"))
def add_pill(
    *,
    title: str,
    what: str,
    why: str,
    when: str,
    where: str,
    how: str,
    how_not: str,
    root: str = ".",
    pill_id: str = "",
    summary: str = "",
    tags: list[str] | None = None,
    work: str = "",
    exit: str = "",  # noqa: A002  the field's name in the model
) -> dict[str, Any]:
    """Create a pill artifact from its guidance fields, the work it belongs to (a task id or a
    drawer plan path) and how it ends (code, atom or delete)."""
    identifier = pill_id.strip() or f"pill-{_slug(title)}"
    _require_pill_work(root, work)
    if exit not in ("code", "atom", "delete"):
        raise OperationError(f"exit must be code, atom or delete, got {exit!r}", fix="add pill --exit atom ...")
    payload = {
        "id": identifier,
        "title": title,
        "status": "active",
        "summary": summary,
        "current_node": "",
        "history": [],
        "what": what,
        "why": why,
        "when": when,
        "where": where,
        "how": how,
        "how_not": how_not,
        "tags": tags or [],
        "pointers": [],
        "work": work.strip(),
        "exit": exit,
    }
    root_path = Path(root).resolve()
    if not _has_store(root_path):
        try:
            data = _validated(models.PillDoc, payload)
        except Exception as exc:  # noqa: BLE001
            raise OperationError(_namespace_hint(exc)) from exc
        rel = f"desk/contexts/{identifier}.md"
        _create_doc(root_path, models.PillDoc, identifier, data, rel)
        return {"pill": identifier, "id": identifier, "path": rel}
    try:
        row = create(root, "PillDoc", payload)
    except Exception as exc:  # noqa: BLE001
        message = _namespace_hint(exc)
        raise OperationError(message) from exc
    return {"pill": row["name"], "id": identifier, "path": row["path"]}


def _pill_work_exists(root: str, work: str) -> bool:
    """A pill's work is a drawer plan (its folder or a file in it) that exists, or a task id in the store."""
    if "/" in work:
        return work.startswith("desk/drawer/plans/") and (Path(root).resolve() / work.rstrip("/")).exists()
    return any(row["name"] == work and is_task_model(root, row["model"]) for row in indexed_documents(_store(root)))


def _require_pill_work(root: str, work: str) -> None:
    if not work.strip():
        raise OperationError("a pill names the work it belongs to", fix="add pill --work <task-id or drawer plan>")
    if not _pill_work_exists(root, work.strip()):
        raise OperationError(f"pill work {work!r} is not a task nor a drawer plan", fix="list tasks")


def _require_refs_exist(root: Path, refs: tuple[str, ...]) -> None:
    """A retirement ref is a document the store tracks, a path in the repo, or a commit."""
    names = {row["name"] for row in indexed_documents(_store(str(root)))}
    for item in refs:
        if item in names or (root / item).exists():
            continue
        probe = subprocess.run(
            ["git", "-C", str(root), "cat-file", "-e", f"{item}^{{commit}}"], capture_output=True, check=False
        )
        if probe.returncode != 0:
            raise OperationError(f"retirement ref {item!r} is not a document, a path nor a commit", fix="list atoms")


@_operation(writes=True, cli=("pill", "retire"))
def pill_retire(pill: str, *, reason: str, ref: list[str] | None = None, root: str = ".") -> dict[str, Any]:
    """Delete a pill whose work is over: it flowed into code or an atom, or no longer applies.

    The reason (and refs, e.g. the atom it graduated to) go to desk/retirements.jsonl, so git keeps
    why it left. Refused while an open task still binds it in its ``pills``.
    """
    clean = " ".join((reason or "").split())
    if not clean:
        raise OperationError("retiring a pill needs a reason", fix="pill retire <id> --reason ...")
    try:
        row = resolve(root, pill)
    except LookupError as exc:
        raise OperationError(str(exc)) from exc
    if row["model"] != "PillDoc":
        raise OperationError(f"{pill} is not a pill")
    bound = sorted(
        doc["name"]
        for doc in indexed_documents(_store(root))
        if is_task_model(root, doc["model"])
        and row["name"] in [str(item) for item in read(root, address(doc["model"], doc["name"])).get("pills") or []]
    )
    if bound:
        raise OperationError(
            f"{row['name']} is bound to open tasks: {', '.join(bound)}", fix="close or unbind them first"
        )
    root_path = Path(root).resolve()
    with _store_tx(root_path):
        refs = tuple(item.strip() for item in ref or [] if item.strip())
        _require_refs_exist(root_path, refs)
        _record_retirement(root_path, row["path"], clean, refs)
        _delete_doc(root_path, root_path / row["path"])
    return {"pill": row["name"], "removed": row["path"], "reason": clean}


@_operation(writes=True, cli=("bind", "pill"))
def bind_pill(task: str, pill: str, *, root: str = ".") -> dict[str, Any]:
    """Bind one pill to one task."""
    row = _task_row(root, task)
    try:
        pill_row = resolve(root, pill)
    except LookupError as exc:
        raise OperationError(str(exc)) from exc
    if pill_row["model"] != "PillDoc":
        raise OperationError(f"{pill!r} is a {pill_row['model']}, not a pill")
    payload = read(root, address(row["model"], row["name"]))
    pills = [str(item) for item in (payload.get("pills") or [])]
    pill_id = pill_row["name"]
    if pill_id not in pills:
        pills.append(pill_id)
    try:
        update_field(root, address(row["model"], row["name"]), "pills", pills)
    except Exception as exc:  # noqa: BLE001
        raise OperationError(str(exc)) from exc
    return {"task": row["name"], "pill": pill_id, "pills": pills}


def _resolved_pills(root: str, pills: Any) -> list[str]:
    """The pill ids of a task draft, each one resolved like ``bind pill`` does."""
    resolved: list[str] = []
    for pill in pills or []:
        try:
            row = resolve(root, str(pill))
        except LookupError as exc:
            raise OperationError(str(exc)) from exc
        if row["model"] != "PillDoc":
            raise OperationError(f"{pill!r} is a {row['model']}, not a pill")
        if row["name"] not in resolved:
            resolved.append(row["name"])
    return resolved


def _drawer_error(message: str) -> None:
    print(f"Error: {message}", flush=True)
    raise SystemExit(1)


def _resolve_drawer(root: str, selector: str) -> str:
    """Resolve a drawer selector to its repo-relative path, with old CLI error shape.

    A selector is a path to a Markdown file inside desk/drawer/ (a plan's README, for one),
    or the name or a unique prefix of a drawer task in desk/drawer/tasks/.
    """
    root_path = Path(root).resolve()
    base = root_path / "desk" / "drawer" / "tasks"
    text = selector.strip()
    if not text:
        _drawer_error("Empty drawer selector")
    candidate = (root_path / text).resolve()
    if candidate.suffix == ".md" and candidate.is_file() and candidate.is_relative_to(root_path / "desk" / "drawer"):
        return candidate.relative_to(root_path).as_posix()
    files = sorted(base.glob("*.md")) if base.is_dir() else []
    exact = [p for p in files if p.stem in (text, f"task-{text}")]
    if len(exact) == 1:
        return exact[0].relative_to(Path(root).resolve()).as_posix()
    if len(exact) > 1:
        _drawer_error(f"Ambiguous drawer selector {text!r}: " + ", ".join(p.name for p in exact))
    prefixed = [p for p in files if p.stem.startswith(text) or p.stem.startswith(f"task-{text}")]
    if len(prefixed) == 1:
        return prefixed[0].relative_to(Path(root).resolve()).as_posix()
    if len(prefixed) > 1:
        _drawer_error(f"Ambiguous drawer selector {text!r}: " + ", ".join(p.name for p in prefixed))
    _drawer_error(f"No drawer task matches selector {text!r}")


_TASK_JSON_FIELDS = (
    "title",
    "why",
    "goal",
    "scope",
    "implementation_path",
    "done_when",
    "validation",
    "references",
    "depends_on",
    "files",
    "pointers",
    "tags",
    "task_type",
    "inherits_from",
    "atoms",
    "pills",
    "from_drawer",
    "closeout_evidence",
)

#: Keys a field source may carry besides the task fields: they map onto a field.
_SOURCE_ALIASES = ("id", "evidence", "inherit_acceptance_context")


def _parse_initial(initial: str) -> dict[str, Any]:
    """The positional JSON payload as a mapping (empty when the CLI carried no payload)."""
    if not initial.strip():
        return {}
    try:
        parsed = json.loads(initial)
    except json.JSONDecodeError as exc:
        raise OperationError(f"initial task data is not valid JSON: {exc.msg}") from exc
    if not isinstance(parsed, dict):
        raise OperationError("initial task data must be a JSON object")
    return parsed


def _read_yaml_source(root: str, from_yaml: str) -> dict[str, Any]:
    """Read an optional YAML task-field source (empty mapping when ``from_yaml`` is blank).

    A relative path resolves under ``root``. Raises ``OperationError`` when the file does not
    exist, is not valid YAML, or does not hold a mapping.
    """
    if not from_yaml.strip():
        return {}
    yaml_path = Path(from_yaml)
    if not yaml_path.is_absolute():
        yaml_path = Path(root).resolve() / yaml_path
    if not yaml_path.is_file():
        raise OperationError(f"from-yaml file not found: {from_yaml}")
    try:
        loaded = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise OperationError(f"from-yaml is not valid YAML: {exc}") from exc
    if not isinstance(loaded, dict):
        raise OperationError("from-yaml must contain a mapping of task fields")
    return loaded


def _merge_source(given: dict[str, Any], mapping: dict[str, Any]) -> None:
    """Layer one field mapping over the draft (later sources win; ``evidence`` aliases the field).

    Raises ``OperationError`` naming every key that is not a task field, instead of dropping it."""
    unknown = sorted(str(key) for key in mapping if key not in _TASK_JSON_FIELDS and key not in _SOURCE_ALIASES)
    if unknown:
        raise OperationError(
            f"Task fields not known: {', '.join(unknown)}",
            fix="Use the field names of deskops add task --help",
        )
    for key in _TASK_JSON_FIELDS:
        if key in mapping:
            given[key] = mapping[key]
    if "id" in mapping:
        given["id"] = mapping["id"]
    if "evidence" in mapping:
        given.setdefault("closeout_evidence", mapping["evidence"])


_EXPLICIT_TASK_KEYS = (
    "title",
    "why",
    "goal",
    "scope",
    "implementation_path",
    "done_when",
    "validation",
    "references",
    "depends_on",
    "files",
    "pointers",
    "tags",
    "inherits_from",
    "atoms",
    "from_drawer",
)


@dataclass
class _TaskFields:
    """The explicit add-task arguments travelling together; explicit values win over sources."""

    title: str = ""
    why: str = ""
    goal: str = ""
    scope: str = ""
    implementation_path: str = ""
    done_when: str = ""
    validation: list[str] | None = None
    references: list[str] | None = None
    depends_on: list[str] | None = None
    files: list[str] | None = None
    pointers: list[str] | None = None
    tags: list[str] | None = None
    inherits_from: list[str] | None = None
    atoms: list[str] | None = None
    from_drawer: str = ""
    task_type: str = "task.code"
    evidence: list[str] | None = None
    inherit_acceptance_context: bool = False

    def apply(self, given: dict[str, Any]) -> None:
        for key in _EXPLICIT_TASK_KEYS:
            value = getattr(self, key)
            if value not in (None, "", []):
                given[key] = value
        if self.evidence:
            given["closeout_evidence"] = self.evidence
        if self.task_type != "task.code" or "task_type" not in given:
            given["task_type"] = self.task_type
        if self.inherit_acceptance_context:
            given["inherit_acceptance_context"] = True


_TASK_PAYLOAD_DEFAULTS: tuple[tuple[str, Any], ...] = (
    ("why", "Not provided."),
    ("implementation_path", ""),
    ("done_when", ""),
    ("validation", []),
    ("references", []),
    ("depends_on", []),
    ("files", []),
    ("pointers", []),
    ("tags", []),
    ("inherits_from", []),
    ("atoms", []),
    ("pills", []),
    ("from_drawer", ""),
    ("closeout_evidence", []),
)


def _task_payload(task_id: str, given: dict[str, Any], kind: str) -> dict[str, Any]:
    """The validated draft as a creation payload: required fields plus defaulted optionals."""
    payload = {
        "id": task_id,
        "title": given["title"],
        "goal": given["goal"],
        "scope": given["scope"],
        "task_type": kind,
        "inherit_acceptance_context": bool(given.get("inherit_acceptance_context", False)),
    }
    for key, default in _TASK_PAYLOAD_DEFAULTS:
        payload[key] = given.get(key) or (list(default) if isinstance(default, list) else default)
    return payload


@_operation(writes=True, cli=("add", "task"))
def add_task(
    initial: str = "",
    *,
    root: str = ".",
    title: str = "",
    why: str = "",
    goal: str = "",
    scope: str = "",
    implementation_path: str = "",
    done_when: str = "",
    validation: list[str] | None = None,
    references: list[str] | None = None,
    depends_on: list[str] | None = None,
    files: list[str] | None = None,
    pointers: list[str] | None = None,
    tags: list[str] | None = None,
    task_type: str = "task.code",
    evidence: list[str] | None = None,
    inherits_from: list[str] | None = None,
    atoms: list[str] | None = None,
    inherit_acceptance_context: bool = False,
    from_drawer: str = "",
    from_yaml: str = "",
) -> dict[str, Any]:
    """Create a task on the board from its title, goal and scope.

    ``initial`` may carry a JSON object with task fields (the CLI's positional
    payload); explicit arguments win over it. The task type fixes how it closes.
    """
    given: dict[str, Any] = {}
    _merge_source(given, _parse_initial(initial))
    _merge_source(given, _read_yaml_source(root, from_yaml))
    _TaskFields(
        title=title,
        why=why,
        goal=goal,
        scope=scope,
        implementation_path=implementation_path,
        done_when=done_when,
        validation=validation,
        references=references,
        depends_on=depends_on,
        files=files,
        pointers=pointers,
        tags=tags,
        inherits_from=inherits_from,
        atoms=atoms,
        from_drawer=from_drawer,
        task_type=task_type,
        evidence=evidence,
        inherit_acceptance_context=inherit_acceptance_context,
    ).apply(given)
    source = ""
    if str(given.get("from_drawer") or "").strip():
        source = _resolve_drawer(root, str(given["from_drawer"]))
        given["from_drawer"] = f"{source}@{_committed_sha(root, source)}"
    try:
        kinds = task_models(root)
        kind = validate_task_draft(given, kinds)
    except ValueError as exc:
        raise OperationError(str(exc)) from exc
    _require_dependencies(root, given.get("depends_on"))
    given["pills"] = _resolved_pills(root, given.get("pills"))
    model = kinds[kind]
    task_id = str(given.get("id") or f"task-{_slug(str(given['title']))}")
    try:
        row = create(root, model.__name__, _task_payload(task_id, given, kind))
    except Exception as exc:  # noqa: BLE001
        message = _namespace_hint(exc)
        if message != str(exc):
            raise OperationError(message) from exc
        raise
    if source.startswith("desk/drawer/tasks/"):
        _delete_doc(Path(root).resolve(), Path(root).resolve() / source)  # in the store's transaction
    return _summary(root, row)


def _batch_id(item: dict[str, Any]) -> str:
    return str(item.get("id") or f"task-{_slug(str(item.get('title') or ''))}")


def _batch_order(items: list[dict[str, Any]]) -> list[int]:
    """Positions in an order where a task comes after the tasks of the same list it depends on."""
    ids = {_batch_id(item): index for index, item in enumerate(items)}
    order: list[int] = []
    placing: set[int] = set()

    def place(index: int) -> None:
        if index in order or index in placing:
            return
        placing.add(index)
        for dep in items[index].get("depends_on") or []:
            if str(dep) in ids:
                place(ids[str(dep)])
        order.append(index)

    for index in range(len(items)):
        place(index)
    return order


@_operation(writes=True, cli=("add", "tasks"))
def add_tasks(from_yaml: str, *, root: str = ".") -> list[dict[str, Any]]:
    """Create several tasks from a YAML list of task-field mappings, all or none.

    A task may depend on another of the same list. If one fails, none is left and no drawer item
    is deleted; the error names its position and id.
    """
    path = Path(from_yaml) if Path(from_yaml).is_absolute() else Path(root).resolve() / from_yaml
    if not path.is_file():
        raise OperationError(f"from-yaml file not found: {from_yaml}")
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, list) or not all(isinstance(item, dict) for item in loaded):
        raise OperationError("add tasks needs a YAML list of task-field mappings")
    created: list[dict[str, Any]] = []
    with transaction(_store(root), pythonpath=str(Path(root).resolve())):
        for index in _batch_order(loaded):
            item = loaded[index]
            try:
                created.append(
                    add_task(json.dumps(item), root=root, task_type=str(item.get("task_type") or "task.code"))
                )
            except Exception as exc:  # noqa: BLE001
                raise OperationError(f"task {index + 1} ({_batch_id(item)}): {exc}") from exc
    return created


def _committed_sha(root: str, rel: str) -> str:
    """The last commit that has ``rel`` as it is now; the task's pointer to its deleted origin."""
    top = Path(root).resolve()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", rel], cwd=top, capture_output=True, text=True)
    sha = subprocess.run(["git", "log", "-1", "--format=%H", "--", rel], cwd=top, capture_output=True, text=True)
    if dirty.returncode or dirty.stdout.strip() or not sha.stdout.strip():
        raise OperationError(
            f"{rel} has changes that are not committed; the task's pointer to it would not resolve",
            fix=f"commit {rel} first",
        )
    return sha.stdout.strip()


def _is_manual_back(edge: Any) -> bool:
    attributes = (edge.metadata or {}).get("attributes", {})
    return bool(attributes.get("manual")) and not attributes.get("terminal")


def _manual_back_relation(store: Path, node: str, task: str) -> str:
    """The manual way back from ``node``; the refusal points at what to read instead."""
    manual = [edge.relation for edge in edges_from(store, address("RitualDoc", node)) if _is_manual_back(edge)]
    if not manual:
        raise OperationError(f"there is no manual way back from {node}", fix=f"next {task}")
    return manual[0]


def _blocked_detail(taken: Any) -> str:
    """Why a task cannot advance: the rules' findings, else what the lifecycle still waits for."""
    blocked = "; ".join(_finding_text(finding) for finding in taken.findings)
    if blocked:
        return blocked
    waiting = ", ".join(str(item.get("relation")) for item in taken.waiting)
    if waiting:
        return f"no transition out of {taken.source} holds yet (waiting: {waiting})"
    return f"no transition out of {taken.source} applies"


@_operation(writes=True, cli=("advance", "task"))
def advance_task(
    task: str, *, back: bool = False, reason: str = "", version: str = "", root: str = "."
) -> dict[str, Any]:
    """Advance a task through its lifecycle, or take it back with ``back`` and a ``reason``.

    ``version`` is the ``revision`` of the task view the caller read: if the task changed since,
    the advance is refused (stale version).
    """
    if reason and not back:
        raise OperationError("--reason only goes with --back.", fix=f'advance task {task} --back --reason "<why>"')
    if back and not reason.strip():
        raise OperationError(
            '--back needs --reason "<text>" (why the task goes back).',
            fix=f'advance task {task} --back --reason "<why>"',
        )
    row = _task_row(root, task)
    if version:
        from .vistas import task_revision

        if task_revision(task, Path(root).resolve()) != version:
            raise StaleVersion(
                f"{task} changed since it was read (version {version[:12]}); read it again.", fix=f"show task {task}"
            )
    data = read(root, address(row["model"], row["name"]))
    relation: str | None = None
    note: str | None = None
    if back:
        relation = _manual_back_relation(_store(root), str(data.get("current_node") or ""), task)
        note = reason.strip()
    taken = take_transition(
        _store(root),
        address(row["model"], row["name"]),
        relation=relation,
        note=note,
        pythonpath=str(Path(root).resolve()),
    )
    if not taken.taken:
        raise OperationError(_blocked_detail(taken), fix=f"next {task}")
    retired: list[str] = []
    if not back:  # C6: an answered question ends when its task moves on
        from .hitl import retire_answered_questions

        retired = retire_answered_questions(root, row["name"])
    return {
        "retired_questions": retired,
        "task": row["name"],
        "status": read(root, address(row["model"], row["name"])).get("status", ""),
        "current_node": taken.target,
        "relation": taken.relation,
        "taken": True,
    }
