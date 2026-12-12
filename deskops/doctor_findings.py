"""What `deskops doctor` finds, split into errors and alerts.

An **error** is something broken: the desk cannot be worked as it is (missing structure, a
store that cannot be read, a document its own model cannot read, an unregistered model, a
tracked document that is gone). It makes `doctor` fail.

An **alert** is the store having moved under an expected change: a document edited, moved or
added by hand, a model contract that changed. Nothing is broken; the store just has not
registered the change yet. An alert does not make `doctor` fail, and it is always printed,
with the command that registers it (`deskops desk update --apply`).

The rule is sldb's (docs/architecture/code-anchoring.md in sldb, section 10); deskops applies
it to the desk so that a file moved or edited is no longer reported as a broken desk.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Any

import yaml

REGISTER = "deskops desk update --apply"

#: The finding sldb writes for a tracked document its model rejects (inbox 3895e9f7, H1).
INVALID_DOCUMENT_CODE = "store/doc-invalid"

# Per-document notes of `sldb stores check`: the document is fine, or it moved under an
# expected change. Any other note (`missing`, or one this deskops does not know) is an error.
# A `contract_mutation` is not a per-document edit: every document of the model carries the
# note when the model's contract changed, so it is reported once per model (see
# `read_store_check`), never as a mass of `Edited:` lines.
CLEAN_NOTES = frozenset({"ok", "benign_mutation", "contract_mutation"})
ALERT_NOTES = {
    "data_mutation": "edited since the store indexed it",
}


@dataclass
class Findings:
    errors: list[str] = field(default_factory=list)
    alerts: list[str] = field(default_factory=list)
    fixed: list[str] = field(default_factory=list)
    manual: list[str] = field(default_factory=list)
    #: Review receipts whose subject is gone with no closeout on record (see ``read_store_check``).
    lost: list[str] = field(default_factory=list)


@dataclass
class StoreDocs:
    """What `sldb stores check --format json` says about the desk's tracked documents."""

    tracked: set[Path] = field(default_factory=set)
    by_model: list[tuple[str | None, Path]] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    missing: list[Path] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)
    store_alerts: list[str] = field(default_factory=list)
    lost_receipts: list[str] = field(default_factory=list)
    store_errors: list[str] = field(default_factory=list)
    #: Models whose contract changed under their documents, once per model (see `read_store_check`).
    contract_models: list[str] = field(default_factory=list)


def read_store_check(root: Path, payload: dict[str, Any]) -> StoreDocs:
    """Sort each tracked desk document of a `stores check` payload into clean, changed or broken.

    A receipt (``ReviewDoc``) whose subject task is `lost` is audit of a task that closed: when
    the git history holds the task's closeout it is not reported; otherwise it goes to
    ``lost_receipts``, which no desk command repairs.
    """
    docs = StoreDocs()
    for model in payload.get("models", []):
        for doc in model.get("documents", []):
            _read_doc(root, model.get("name"), doc, docs)
    alerts = _store_level_alerts(payload) + _contract_alerts(payload, docs.contract_models)
    closed: set[str] | None = None
    for text, entry in alerts:
        target = _lost_receipt_task(entry)
        if target is None:
            docs.store_alerts.append(text)
            continue
        closed = closed_task_ids(root) if closed is None else closed
        if target not in closed:
            docs.lost_receipts.append(text)
    # A missing document is read from its note, where it can be paired into a move. A
    # store/doc-invalid document is named by invalid_document_findings, with its path.
    docs.store_errors = [
        _entry_text(e)
        for e in payload.get("errors") or []
        if not str(_code(e)).endswith(("missing", "doc_invalid"))
    ]
    return docs


def _read_doc(root: Path, model_name: str | None, doc: dict[str, Any], docs: StoreDocs) -> None:
    if not (rel := doc.get("path")):
        return
    path = (root / rel).resolve()
    docs.tracked.add(path)
    if not rel.startswith("desk/"):
        return
    docs.by_model.append((model_name, path))
    note = doc.get("note")
    if note == "contract_mutation" and model_name and model_name not in docs.contract_models:
        docs.contract_models.append(model_name)
    if note in ALERT_NOTES:
        docs.changed.append(f"{rel} ({ALERT_NOTES[note]})")
    elif note == "missing":
        docs.missing.append(path)
    elif note == "doc_invalid":
        pass  # named from sldb's `store/doc-invalid` finding, once, by invalid_document_findings
    elif note not in CLEAN_NOTES:
        docs.unknown.append(f"{rel} ({note})")


def _store_level_alerts(payload: dict[str, Any]) -> list[tuple[str, Any]]:
    """Store-wide moves as ``(text, entry)``: the `alerts` sldb reports, or what older sldb
    versions only implied (``entry`` None)."""
    if "alerts" in payload:
        return [(_entry_text(a), a) for a in payload.get("alerts") or [] if not _is_document_alert(a)]
    moved = [f"model contract changed: {name}" for name in payload.get("moved_contracts") or []]
    roster = [f"document list of {name} not reindexed" for name in payload.get("roster_only") or []]
    return [(text, None) for text in moved + roster]


_LOST_TARGET = re.compile(r"->\s+[A-Za-z0-9_]+:(\S+?): lost\b")


def _contract_alerts(payload: dict[str, Any], contract_models: list[str]) -> list[tuple[str, Any]]:
    """One alert per model whose contract changed: the summary's `moved_contracts` plus the
    models its documents carry a `contract_mutation` note for, deduplicated against the
    store-level alerts already read (``_store_level_alerts`` repeats `moved_contracts` only
    for payloads without an `alerts` list, so a current payload would otherwise lose it)."""
    names = list(dict.fromkeys([*(payload.get("moved_contracts") or []), *contract_models]))
    existing = {text for text, _entry in _store_level_alerts(payload)}
    return [
        (text, None)
        for name in names
        for text in [f"model contract changed: {name}"]
        if text not in existing
    ]


def _lost_receipt_task(entry: Any) -> str | None:
    """The task id a ReviewDoc's lost `subject` anchor pointed to, else None (any other alert)."""
    if not isinstance(entry, dict) or _code(entry) != "anchors/doc_lost":
        return None
    if not str(entry.get("subject") or "").startswith("ReviewDoc:"):
        return None
    match = _LOST_TARGET.search(str(entry.get("what") or ""))
    return match.group(1) if match else None


def closed_task_ids(root: Path) -> set[str]:
    """Task ids with a closeout commit in git: its trailers carry Closeout-Mode or Run-Id
    (``deskops closeout commit`` / ``resolved-by`` / ``supersede``), not just a Task-Id."""
    import re
    import subprocess

    fmt = "%(trailers:key=Task-Id,valueonly,separator=%x1d)%x1e%(trailers:key=Closeout-Mode,valueonly,separator=%x1d)%x1e%(trailers:key=Run-Id,valueonly,separator=%x1d)%x1e%s%x1f"
    result = subprocess.run(["git", "log", f"--format={fmt}"], cwd=root, capture_output=True, text=True, check=False)
    closed: set[str] = set()
    if result.returncode != 0:
        return closed
    for record in result.stdout.split("\x1f"):
        parts = record.strip("\n").split("\x1e")
        if len(parts) == 4 and (parts[1].strip() or parts[2].strip()):
            closed |= {t.strip() for t in parts[0].split("\x1d") if t.strip()}
        if len(parts) == 4:
            # canonical subject of ``deskops closeout commit`` (optionally ``[skip ci]``): whole id only
            found = re.fullmatch(r"closeout: (\S+)(?:\s+\[skip ci\])?", parts[3].strip())
            if found:
                closed.add(found.group(1))
    return closed


def _is_document_alert(alert: Any) -> bool:
    """A per-document alert is already reported from that document's note."""
    return str(_code(alert)).endswith(("data_mutation", "contract_mutation"))


def _code(entry: Any) -> str:
    """The entry's code with `-` read as `_`: sldb writes `store/data-mutation`."""
    return str(entry.get("code", "")).replace("-", "_") if isinstance(entry, dict) else ""


def _entry_text(entry: Any) -> str:
    if not isinstance(entry, dict):
        return str(entry)
    subject, what = entry.get("subject") or "", entry.get("what") or entry.get("code") or ""
    return f"{subject}: {what}" if subject else str(what)


def moved_documents(root: Path, missing: list[Path], untracked: list[Path]) -> tuple[list[str], list[Path], list[Path]]:
    """Pair a tracked document that is gone with an untracked one of the same file name.

    That pair is a file moved by hand, an expected change; returns the moves, then what is
    left of each list.
    """
    by_name = {p.name: p for p in untracked}
    moves, gone = [], []
    for old in missing:
        if (new := by_name.pop(old.name, None)) is not None:
            moves.append(f"{old.relative_to(root)} -> {new.relative_to(root)}")
        else:
            gone.append(old)
    return moves, gone, list(by_name.values())


#: The fields of a lifecycle ``RelationDoc`` that govern a transition: a difference there breaks
#: ``deskops advance`` (an error); any other difference of a managed seed is an alert (b1).
TRANSITION_FIELDS = frozenset({"source_id", "target_id", "relation_type", "condition", "attributes"})

#: The write provenance sldb adds to a document it edits (``sldb: {by, at, authority, via}``):
#: not a field of the seed, so it is named only when nothing else differs.
PROVENANCE_KEY = "sldb"


@dataclass(frozen=True)
class SeedDrift:
    """A managed seed of the desk that differs from the deskops package."""

    path: str
    fields: tuple[str, ...]
    governs_transition: bool

    @property
    def line(self) -> str:
        what = ", ".join(self.fields)
        return (
            f"lifecycle seed out of date: {self.path} differs from the deskops package ({what}). "
            f"Fix: {REGISTER}"
        )


def _frontmatter(text: str) -> dict[str, Any]:
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    try:
        data = yaml.safe_load(parts[1])
    except yaml.YAMLError:
        return {}
    return data if isinstance(data, dict) else {}


def _body(text: str) -> str:
    parts = text.split("---", 2) if text.startswith("---") else ["", "", text]
    return parts[2] if len(parts) == 3 else text


def _without_hooks(front: dict[str, Any]) -> dict[str, Any]:
    """``front`` without ``attributes.hooks``, the part of a lifecycle edge the desk owns."""
    attributes = front.get("attributes")
    if not isinstance(attributes, dict) or "hooks" not in attributes:
        return front
    return {**front, "attributes": {k: v for k, v in attributes.items() if k != "hooks"}}


def seed_drift(rel: str, package_text: str, desk_text: str) -> SeedDrift:
    """How the desk's copy of a managed seed differs from the package's: the top-level
    frontmatter keys whose values differ, sorted, without sldb's write provenance; ``body``
    when only the text below the frontmatter differs."""
    package, desk = _without_hooks(_frontmatter(package_text)), _without_hooks(_frontmatter(desk_text))
    differ = sorted(k for k in set(package) | set(desk) if package.get(k) != desk.get(k))
    fields = tuple(k for k in differ if k != PROVENANCE_KEY)
    if not fields:
        fields = ("body",) if _body(package_text) != _body(desk_text) else tuple(differ)
    is_edge = "relation_type" in package and "target_id" in package
    return SeedDrift(rel, fields, is_edge and bool(TRANSITION_FIELDS & set(fields)))


def print_findings(findings: Findings, *, repair: bool) -> None:
    """Errors first, then alerts with the command that registers them, then what was repaired."""
    _section("Errors (the desk is broken):", findings.errors + findings.manual)
    if findings.alerts:
        _section("Alerts (the store moved under an expected change; nothing is broken):", findings.alerts)
        print(f"  register edits, moves and new documents with: {REGISTER}")
    if findings.lost:
        _section(
            "Alerts (review receipts whose task is gone with no closeout on record; nothing is broken):",
            findings.lost,
        )
        print(
            "  the task was deleted without closeout: restore it from git or close it with "
            "`deskops closeout resolved-by`."
        )
    if findings.fixed:
        _section("Repairs applied:", findings.fixed)
    if findings.errors and not repair:
        print("\nRun with --repair to attempt automatic fixes.")


def _section(title: str, lines: list[str]) -> None:
    if lines:
        print(title)
        for line in lines:
            print(f"- {line}")


def invalid_document_findings(payload: dict[str, Any]) -> list[tuple[str, str]]:
    """``(relative path, what sldb says)`` for each document it names ``store/doc-invalid``.

    Ordered by path. The finding carries the model's rejection (the validator's first errors);
    the path is the one the store tracks for ``<model>:<document>``, so a caller can leave out
    the documents its own frontmatter listing already reported (g3).
    """
    paths = {
        (str(model.get("name") or ""), str(doc.get("name") or "")): str(doc["path"])
        for model in payload.get("models") or []
        for doc in model.get("documents") or []
        if doc.get("path") and doc.get("name")
    }
    found: dict[str, str] = {}
    for entry in payload.get("errors") or []:
        if not isinstance(entry, dict) or entry.get("code") != INVALID_DOCUMENT_CODE:
            continue
        subject = str(entry.get("subject") or "")
        model, _sep, name = subject.partition(":")
        rel = paths.get((model, name or str(entry.get("document") or "")))
        if rel is None:
            match = re.search(r" rejects (.+?): \d+ validation error", str(entry.get("what") or ""))
            rel = match.group(1) if match else ""
        if rel:
            found[rel] = str(entry.get("what") or "its model rejects it")
    return sorted(found.items())


def invalid_task_paths(root: Path) -> set[str]:
    """The task files the frontmatter listing reports, so a store finding does not repeat them."""
    from deskops.task_migrations import legacy_task_states

    migratable, unmigratable = legacy_task_states(root)
    return {state.rel for state in [*migratable, *unmigratable]}


def invalid_task_findings(root: Path) -> list[str]:
    """One error per task the model rejects, read from its frontmatter so none hides the rest.

    `sldb stores check` names each rejected document as `store/doc-invalid` and goes on; doctor
    reads every task itself, with the file, the validator's text, and what fixes it,
    `deskops desk update --apply` when the migration table decides its state, or the owner's
    decision otherwise (b1).
    """
    from deskops.task_migrations import legacy_task_states

    migratable, unmigratable = legacy_task_states(root)
    lines = [
        (state.rel, f"Invalid task document: {state.rel}: {'; '.join(state.errors)}. Migrate it with {REGISTER}.")
        for state in migratable
    ]
    lines += [(state.rel, f"Invalid task document: {state.finding()}") for state in unmigratable]
    return [line for _rel, line in sorted(lines)]
