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

from sldb.api import ViewDoc, extract_payload, run_view

from ..documents import name_of
from .closeout import _declared_floor, _evidence_found, _order_kinds
from .interface import OperationError, _store

CONTRACT = 1
BOARD = Path("desk/tasks/Board.md")
NODES = ("ritual-execution", "ritual-testing", "ritual-closeout")
_STAMP = re.compile(r"^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})-")


def _rows(result: dict[str, Any], key: str) -> list[dict[str, Any]]:
    """The rows of a view section, grouped or plain, as one flat list."""
    section = (result.get("sections") or {}).get(key) or {}
    if "groups" in section:
        return [row for group in section["groups"] for row in group["rows"]]
    return list(section.get("rows") or [])


def _packaged_view(name: str) -> Any:
    """The ViewDoc `name` as this package ships it (``data/views/<name>.md``)."""
    text = (Path(__file__).resolve().parents[1] / "data" / "views" / f"{name}.md").read_text(encoding="utf-8")
    return ViewDoc.model_validate(extract_payload(ViewDoc, text))


def _run(root: Path, name: str, params: dict[str, str] | None = None) -> dict[str, Any]:
    """The packaged ViewDoc `name` run over the desk's store without being stored.

    The store may still carry an older ``name`` ViewDoc (the one the previous package seeded
    from its own files), so the view this package ships is the one evaluated: ``run_view``
    takes it as a ViewDoc and does not read the store's copy.
    """
    return run_view(_store(str(root)), _packaged_view(name), params)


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


def _pills(row: dict[str, Any]) -> list[dict[str, Any]]:
    """A row's joined pills (``pill_docs``) flattened to the contract; a task's carry their text."""
    pills = []
    for entry in row.get("pill_docs") or []:
        data = entry["fields"]
        name = name_of(entry["export_id"])
        pill = {"id": data.get("id") or name, "title": data.get("title") or "", "source": entry["source"]}
        if entry["source"] == "task":
            pill.update({key: data.get(key) for key in ("what", "when", "how_not")})
        pills.append(pill)
    return pills


def _closeout(root: Path, fields: dict[str, Any]) -> dict[str, Any]:
    floor = _declared_floor(str(fields.get("task_type") or "task.code"))
    extras = [str(item) for item in (fields.get("closeout_evidence") or []) if str(item) not in floor]
    declared = _order_kinds([*floor, *extras])
    found = _evidence_found(root, fields, declared)
    found_kinds = [kind for kind in declared if found.get(kind)]
    at_closeout = str(fields.get("current_node") or "") == "ritual-closeout"
    return {
        "ok": all(found.get(kind) for kind in floor),
        "declared": declared,
        "found": found_kinds,
        "summary": f"declared {', '.join(declared) or 'nothing'}; found {', '.join(found_kinds) or 'nothing'}",
        "implicit_code": not bool(fields.get("closeout_evidence")),
        "alerts": [],
        "evidence": [
            {
                "gate": kind,
                "evidence": found.get(kind, []),
                "state": "holds" if found.get(kind) else ("failing" if at_closeout else "pending"),
                "findings": [] if found.get(kind) else [{"code": "missing-evidence", "message": f"no {kind} evidence"}],
            }
            for kind in declared
        ],
    }


def _card(root: Path, row: dict[str, Any], rituals: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    fields = row["fields"]
    node = str(_field(fields, "current_node"))
    atoms = [
        {
            "id": data.get("id") or name_of(entry["export_id"]),
            "title": data.get("title") or "",
            "question": data.get("five_wh_one_plus") or "",
            "answer": data.get("answer") or "",
        }
        for entry in row.get("atom_docs") or []
        for data in [entry["fields"]]
    ]
    return {
        "id": _field(fields, "id", row["name"]),
        "title": _field(fields, "title"),
        "status": _field(fields, "status"),
        "task_type": _field(fields, "task_type"),
        "current_node": node,
        "tags": [str(tag) for tag in _items(fields.get("tags__effective"))],
        "why": _field(fields, "why"),
        "goal": _field(fields, "goal"),
        "owner": fields.get("owner"),
        "host": fields.get("host"),
        "path": row["path"],
        "next": _ritual_next(node, (rituals or {}).get(node)),
        "gates": row["gates"],
        "gates_holding": row["gates_holding"],
        "gates_total": row["gates_total"],
        "closeout": _closeout(root, fields),
        "pills": _pills(row),
        "atoms": atoms,
    }


def _column(
    node: str, rows: list[dict[str, Any]], root: Path, rituals: dict[str, dict[str, Any]], errors: list[dict[str, str]]
) -> dict[str, Any]:
    """One board column; unreadable rows become errors, not crashes, and a node off the lifecycle is one too."""
    cards = []
    for row in rows:
        try:
            cards.append(_card(root, row, rituals))
        except Exception as exc:  # noqa: BLE001
            errors.append({"reference": row["path"], "cause": str(exc)})
    ritual = (rituals.get(node) or {}).get("fields") or {}
    if node not in NODES:
        errors.append({"reference": node, "cause": "task node is not in the task lifecycle"})
    return {
        "node": node,
        "phase": node.removeprefix("ritual-"),
        "purpose": _field(ritual, "purpose") or _field(ritual, "trigger") if node in NODES else "",
        "in_lifecycle": node in NODES,
        "count": len(cards),
        "tasks": cards,
    }


def _phases(board: dict[str, Any]) -> list[dict[str, Any]]:
    """The board's phases, each task entry joined by the view (``complete`` from the task's computed field)."""
    return [
        {
            "id": str(_field(phase, "id")),
            "complete": phase.get("complete", True),
            "tasks": [
                {
                    "id": _field(entry["fields"], "id", name_of(entry["export_id"])),
                    "title": _field(entry["fields"], "title"),
                    "status": _field(entry["fields"], "status"),
                    "current_node": _field(entry["fields"], "current_node"),
                    "complete": entry["fields"]["complete"],
                }
                if entry.get("resolved", True)
                else {"id": entry["ref"], "complete": False}
                for entry in phase.get("tasks") or []
            ],
            "integration": phase.get("integration") or {"validation": [], "closing_commit": None},
        }
        for phase in board["fields"].get("phases") or []
    ]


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
        receipts.append(
            {
                "id": _field(item_fields, "id", item["name"]),
                "kind": _field(item_fields, "kind"),
                "verdict": _field(item_fields, "verdict"),
                "anchor_state": _field(item_fields, "subject__anchor_state", "intact"),
                "created_at": _field(item_fields, "created_at"),
                "engine": _field(item_fields, "engine"),
                "summary": _field(item_fields, "summary"),
                "reason": _field(item_fields, "reason"),
                "disposed_by": _field(item_fields, "disposed_by"),
                "disposed_at": _field(item_fields, "disposed_at"),
                "revision": hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else "",
            }
        )
    return sorted(receipts, key=lambda item: (item["created_at"], item["id"]))


def _ritual_next(node: str, ritual_row: dict[str, Any] | None) -> dict[str, Any] | None:
    """The ritual row's next actions as the contract's ``next``, or None without a ritual."""
    if ritual_row is None:
        return None
    ritual = ritual_row["fields"]
    return {
        "phase": node.removeprefix("ritual-"),
        "ritual": ritual_row["path"],
        "next_actions": _items(ritual.get("next_actions") or ritual.get("steps")),
        "advance_when": _items(ritual.get("advance_when")),
    }


def _next_report(result: dict[str, Any], node: str) -> dict[str, Any] | None:
    """The next ritual's actions, or None when the node names no ritual."""
    return _ritual_next(node, next((item for item in _rows(result, "rituals") if item["name"] == node), None))
