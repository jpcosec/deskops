"""The contract shape of the R6 views: cards, columns, phases and detail over ViewDoc rows.

``vistas`` runs the ViewDocs and assembles the envelopes; everything here turns rows
into the contract of docs/deskops-ui.md. Like the other operation modules, this one
must never be imported before ``interface`` in a fresh interpreter (it reports
through ``OperationError``).
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from sldb.stores.open_store import open_store
from sldb.views.run_view import run_section
from sldb.views.view_links import view_needs_linked
from sldb.views.view_reading import ViewReading
from sldb.views.view_revision import revision
from sldb.views.view_rows import resolve_params
from sldb.views.view_source import view_node
from sldb.views.view_within import nest_sections

from ..documents import read
from .closeout import _declared_floor, _evidence_found, _order_kinds
from .interface import OperationError, _store

CONTRACT = 1
BOARD = Path("desk/tasks/Board.md")
NODES = ("ritual-execution", "ritual-testing", "ritual-closeout")
# The lifecycle gates in lifecycle order, as the board/task ViewDocs declare them.
RELATIONS = ("task_hands_to_testing", "task_hands_to_closeout", "task_returns_to_execution", "task_completes")
_STAMP = re.compile(r"^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})-")


def _rows(result: dict[str, Any], key: str) -> list[dict[str, Any]]:
    """The rows of a view section, grouped or plain, as one flat list."""
    section = (result.get("sections") or {}).get(key) or {}
    if "groups" in section:
        return [row for group in section["groups"] for row in group["rows"]]
    return list(section.get("rows") or [])


def _packaged_view(name: str) -> Any:
    """The ViewDoc `name` as this package ships it (``data/views/<name>.md``)."""
    from sldb.api import ViewDoc, extract_payload

    text = (Path(__file__).resolve().parents[1] / "data" / "views" / f"{name}.md").read_text(encoding="utf-8")
    return ViewDoc.model_validate(extract_payload(ViewDoc, text))


def _run(root: Path, name: str, params: dict[str, str] | None = None) -> dict[str, Any]:
    """The packaged ViewDoc `name` evaluated on the desk's store.

    The store may still carry an older ``name`` ViewDoc (the one the previous package seeded
    from its own files), so the view this package ships is evaluated over the store's
    documents instead of the store's copy: same evaluation as ``sldb.api.run_view``.
    """
    store = _store(str(root))
    reading = ViewReading(open_store(store, mode="readonly").store_path)
    view = _packaged_view(name)
    node = view_node(reading.index, name, reading.store_path)
    values = resolve_params(view, dict(params or {}))
    if view_needs_linked(reading.store_path, view, values, reading.index):
        reading.widen()
    sections = {section.key: run_section(reading, view, section, values) for section in view.sections}
    nest_sections(reading, view, sections)
    stamp = revision(reading.store_path, reading.index, reading.rows, node, reading.rule_ids)
    return {"view": view.name, "params": values, "revision": stamp, "sections": sections}


def _rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _field(fields: dict[str, Any], key: str, default: Any = "") -> Any:
    """A field as text (missing is `default`)."""
    return fields.get(key) or default


def _items(value: Any) -> list[Any]:
    """A list field as a list (missing is empty)."""
    return list(value or [])


def _board_row(result: dict[str, Any], root: Path) -> dict[str, Any]:
    """The board section's row, or the same refusal as a desk without a board."""
    rows = _rows(result, "board")
    if not rows:
        raise OperationError(f"No desk board at {root / BOARD}; run 'deskops init' first.")
    return rows[0]


def _by_ref(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """View rows by every name a reference may use (id, stem, name, path)."""
    by_ref: dict[str, dict[str, Any]] = {}
    for row in rows:
        keys = (str(row["fields"].get("id") or ""), Path(row["path"]).stem, row["name"], row["path"])
        for key in keys:
            if key:
                by_ref.setdefault(key, row)
    return by_ref


def _ref_doc(lookup: dict[str, dict[str, Any]], selector: str) -> dict[str, Any] | None:
    """A pill/atom reference as its view row's fields (None when it resolves nowhere)."""
    selector = str(selector).strip()
    row = lookup.get(selector) or lookup.get(Path(selector).stem)
    if row is None and ":" in selector:
        bare = selector.rsplit(":", 1)[-1]
        row = lookup.get(bare) or lookup.get(Path(bare).stem)
    return row["fields"] if row is not None else None


def _pill(lookup: dict[str, dict[str, Any]], selector: str, source: str) -> dict[str, Any] | None:
    data = _ref_doc(lookup, selector)
    if data is None:
        return None
    pill = {"id": data.get("id") or Path(selector).stem, "title": data.get("title") or "", "source": source}
    if source == "task":
        pill.update({key: data.get(key) for key in ("what", "when", "how_not")})
    return pill


def _board_pills(lookup: dict[str, dict[str, Any]], fields: dict[str, Any]) -> list[dict[str, Any]]:
    """The board's pills resolved to entries (unresolvable ones skipped)."""
    return [
        pill
        for item in _items(fields.get("pills"))
        if (pill := _pill(lookup, str(item), "board")) is not None
    ]


def _atom(lookup: dict[str, dict[str, Any]], selector: str) -> dict[str, Any] | None:
    data = _ref_doc(lookup, selector)
    if data is None:
        return None
    return {
        "id": data.get("id") or Path(selector).stem, "title": data.get("title") or "",
        "question": data.get("five_wh_one_plus") or "", "answer": data.get("answer") or "",
    }


def _gate_summary(edge: dict[str, Any]) -> str:
    """The rule's plain-language demand of a gate (the text before its ``| predicate``), '' when it holds."""
    for item in edge.get("findings") or []:
        text = str(item.get("what") or "").split(" | ", 1)[0].strip()
        if text:
            return text
    return ""


def _gates(row: dict[str, Any]) -> list[dict[str, Any]]:
    """The lifecycle gates in lifecycle order, from the row's holding, blocked and waiting edges."""
    edges: dict[str, tuple[dict[str, Any], bool]] = {}
    for key, holds in (("holding", True), ("blocked", False), ("waiting", False)):
        for edge in row.get(key) or []:
            edges.setdefault(str(edge.get("relation")), (edge, holds))
    gates = []
    for relation in RELATIONS:
        if relation not in edges:
            continue
        edge, holds = edges[relation]
        gates.append({
            "relation_type": relation, "target": str(edge.get("target") or "").rsplit(":", 1)[-1],
            "condition": str((edge.get("metadata") or {}).get("condition") or ""), "holds": holds,
            "summary": _gate_summary(edge),
            "findings": [dict(item) for item in (edge.get("findings") or [])],
        })
    return gates


def _closeout(root: Path, fields: dict[str, Any]) -> dict[str, Any]:
    floor = _declared_floor(str(fields.get("task_type") or "task.code"))
    extras = [str(item) for item in (fields.get("closeout_evidence") or []) if str(item) not in floor]
    declared = _order_kinds([*floor, *extras])
    found = _evidence_found(root, fields, declared)
    found_kinds = [kind for kind in declared if found.get(kind)]
    at_closeout = str(fields.get("current_node") or "") == "ritual-closeout"
    return {
        "ok": all(found.get(kind) for kind in floor), "declared": declared, "found": found_kinds,
        "summary": f"declared {', '.join(declared) or 'nothing'}; found {', '.join(found_kinds) or 'nothing'}",
        "implicit_code": not bool(fields.get("closeout_evidence")), "alerts": [],
        "evidence": [
            {
                "gate": kind, "evidence": found.get(kind, []),
                "state": "holds" if found.get(kind) else ("failing" if at_closeout else "pending"),
                "findings": [] if found.get(kind) else [{"code": "missing-evidence", "message": f"no {kind} evidence"}],
            }
            for kind in declared
        ],
    }


def _tag_value(tags: list[str], namespace: str) -> str | None:
    """The value of the first ``namespace:value`` tag (None when no tag carries it)."""
    prefix = f"{namespace}:"
    return next((tag.split(":", 1)[1] for tag in tags if tag.startswith(prefix)), None)


def _card(
    root: Path, row: dict[str, Any], lookup: dict[str, dict[str, Any]],
    board_pills: list[dict[str, Any]] | None = None, rituals: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    fields = row["fields"]
    node = str(_field(fields, "current_node"))
    tags = [str(tag) for tag in _items(fields.get("tags__effective"))]
    gates = _gates(row)
    pills = [
        pill
        for item in _items(fields.get("pills__effective"))
        if (pill := _pill(lookup, str(item), "task")) is not None
    ]
    for pill in board_pills or []:
        if not any(item["id"] == pill["id"] for item in pills):
            pills.append(pill)
    atoms = [
        atom
        for item in _items(fields.get("atoms__effective"))
        if (atom := _atom(lookup, str(item))) is not None
    ]
    return {
        "id": _field(fields, "id", row["name"]), "title": _field(fields, "title"),
        "status": _field(fields, "status"), "task_type": _field(fields, "task_type"),
        "current_node": str(_field(fields, "current_node")), "tags": tags,
        "why": _field(fields, "why"), "goal": _field(fields, "goal"),
        "owner": fields.get("owner") or _tag_value(tags, "owner"),
        "host": fields.get("host") or _tag_value(tags, "host"), "path": row["path"],
        "next": _ritual_next(node, (rituals or {}).get(node)),
        "gates": gates, "gates_holding": sum(1 for gate in gates if gate["holds"]), "gates_total": len(gates),
        "closeout": _closeout(root, fields), "pills": pills, "atoms": atoms,
    }


def _column_cards(
    root: Path, rows: list[dict[str, Any]], lookup: dict[str, dict[str, Any]],
    board_pills: list[dict[str, Any]], errors: list[dict[str, str]],
    rituals: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """The rows as cards; unreadable rows become errors, not crashes."""
    cards = []
    for row in rows:
        try:
            cards.append(_card(root, row, lookup, board_pills, rituals))
        except Exception as exc:  # noqa: BLE001
            errors.append({"reference": row["path"], "cause": str(exc)})
    return cards


def _board_phases(
    root: Path, board_row: dict[str, Any], rows: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """The board's phases with each task's state, joined to the view's task rows."""
    data = read(root, f"{board_row['model']}:{board_row['name']}")
    by_ref = _by_ref(rows)
    ordered = sorted(rows, key=lambda row: row["path"])
    phases, errors = [], []
    for phase in data.get("phases") or []:
        mapping = phase if isinstance(phase, dict) else phase.model_dump()
        phase_id = str(_field(mapping, "id"))
        ids = _items(mapping.get("tasks"))
        ids += [
            str(_field(item["fields"], "id", item["name"])) for item in ordered
            if item["fields"].get("current_node") and str(_field(item["fields"], "phase")) == phase_id
        ]
        tasks = []
        for task_id in dict.fromkeys(ids):
            row = by_ref.get(str(task_id))
            if row is None:
                tasks.append({"id": task_id, "complete": False})
                errors.append({
                    "reference": str(task_id),
                    "cause": f"phase task does not resolve: {task_id} is not a task of the desk",
                })
                continue
            fields = row["fields"]
            tasks.append({
                "id": _field(fields, "id", row["name"]), "title": _field(fields, "title"),
                "status": _field(fields, "status"), "current_node": _field(fields, "current_node"),
                "complete": _field(fields, "status") == "closed" or _field(fields, "current_node") == "complete",
            })
        phases.append({
            "id": phase_id, "complete": all(task.get("complete") for task in tasks), "tasks": tasks,
            "integration": mapping.get("integration") or {"validation": [], "closing_commit": None},
        })
    return phases, errors


def _extra_columns(
    root: Path, groups: list[dict[str, Any]], lookup: dict[str, dict[str, Any]],
    board_pills: list[dict[str, Any]], errors: list[dict[str, str]],
    rituals: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """One column per off-lifecycle node (each reported as an error)."""
    columns = []
    for node in sorted({(group["value"] or "") for group in groups} - set(NODES)):
        rows = next(group["rows"] for group in groups if (group["value"] or "") == node)
        mine = _column_cards(root, rows, lookup, board_pills, errors, rituals)
        columns.append({
            "node": node, "phase": node, "purpose": "", "in_lifecycle": False,
            "count": len(mine), "tasks": mine,
        })
        errors.append({"reference": node, "cause": "task node is not in the task lifecycle"})
    return columns


def _detail_sections(detail: dict[str, Any], fields: dict[str, Any]) -> None:
    """The task detail's inherited and plain sections, read from the view row."""
    for key in ("why", "goal", "scope", "implementation_path", "done_when", "from_drawer"):
        detail[key] = _field(fields, key)
    detail["validation"] = [str(item) for item in _items(fields.get("validation__effective"))]
    detail["references"] = [str(item) for item in _items(fields.get("references__effective"))]
    for key in ("files", "depends_on", "inherits_from", "history"):
        detail[key] = _items(fields.get(key))


def _receipt_items(result: dict[str, Any], root_path: Path) -> list[dict[str, Any]]:
    """The task's receipts by creation time, with the anchor state sldb derives, who disposed of
    each and its ``revision`` (sha256 of its bytes: the ``version`` ``review_dispose`` guards on)."""
    receipts = []
    for item in _rows(result, "receipts"):
        item_fields = item["fields"]
        file = root_path / item["path"]
        receipts.append({
            "id": _field(item_fields, "id", item["name"]), "kind": _field(item_fields, "kind"),
            "verdict": _field(item_fields, "verdict"),
            "anchor_state": _field(item_fields, "subject__anchor_state", "intact"),
            "created_at": _field(item_fields, "created_at"),
            "engine": _field(item_fields, "engine"), "summary": _field(item_fields, "summary"),
            "reason": _field(item_fields, "reason"),
            "disposed_by": _field(item_fields, "disposed_by"), "disposed_at": _field(item_fields, "disposed_at"),
            "revision": hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else "",
        })
    return sorted(receipts, key=lambda item: (item["created_at"], item["id"]))


def _ritual_next(node: str, ritual_row: dict[str, Any] | None) -> dict[str, Any] | None:
    """The ritual row's next actions as the contract's ``next``, or None without a ritual."""
    if ritual_row is None:
        return None
    ritual = ritual_row["fields"]
    return {
        "phase": node.removeprefix("ritual-"), "ritual": ritual_row["path"],
        "next_actions": _items(ritual.get("next_actions") or ritual.get("steps")),
        "advance_when": _items(ritual.get("advance_when")),
    }


def _next_report(result: dict[str, Any], node: str) -> dict[str, Any] | None:
    """The next ritual's actions, or None when the node names no ritual."""
    return _ritual_next(node, next((item for item in _rows(result, "rituals") if item["name"] == node), None))
