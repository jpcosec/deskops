"""R6 read-only views: board, task, drawer, inbox and agents for a desk UI."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

from sldb.api import extract_payload, indexed_documents, take_transition

from .. import models
from ..documents import read, resolve
from ..models.task_types import TASK_TYPE_MODELS
from .closeout import _declared_floor, _evidence_found, _order_kinds
from .interface import OperationError, _operation, _store, _task_row

CONTRACT = 1
BOARD = Path("desk/tasks/Board.md")
NODES = ("ritual-execution", "ritual-testing", "ritual-closeout")
_INHERITED_TASK_FIELDS = frozenset({"validation", "references"})
_STAMP = re.compile(r"^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})-")
_TASK_MODELS = {model.__name__ for model in TASK_TYPE_MODELS.values()}


def _rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _task_rows(root: Path, *, board_only: bool = True) -> list[dict[str, str]]:
    rows = [row for row in indexed_documents(_store(root)) if row["model"] in _TASK_MODELS]
    if board_only:
        rows = [row for row in rows if row["path"].startswith("desk/tasks/")]
    return sorted(rows, key=lambda row: row["path"])


def _effective(root: Path, data: dict[str, Any], field: str) -> list[str]:
    values = [str(item) for item in (data.get(field) or [])]
    for parent in data.get("inherits_from") or []:
        try:
            parent_row = resolve(root, str(parent))
            parent_data = read(root, f"{parent_row['model']}:{parent_row['name']}")
        except Exception:  # noqa: BLE001 - an unresolved parent is reported by the task view
            continue
        for item in _effective(root, parent_data, field):
            if item not in values:
                values.append(item)
    return values


def _doc(root: Path, selector: str) -> tuple[dict[str, Any], str, Path] | None:
    text = str(selector).strip()
    if not text:
        return None
    candidates = [text, Path(text).stem]
    for candidate in candidates:
        try:
            row = resolve(root, candidate)
            path = root / row["path"]
            data = read(root, f"{row['model']}:{row['name']}")
            return data, row["model"], path
        except Exception:  # noqa: BLE001
            continue
    path = root / text
    if path.is_file():
        try:
            payload = dict(extract_payload(models.AtomDoc, path.read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001
            payload = {}
        return payload, "", path
    return None


def _pill(root: Path, selector: str, source: str) -> dict[str, Any] | None:
    found = _doc(root, selector)
    if found is None:
        return None
    data, _, _ = found
    if not data.get("id") and not data.get("title"):
        return None
    task_guidance = {"what": data.get("what"), "when": data.get("when"), "how_not": data.get("how_not")}
    return {
        "id": data.get("id") or Path(selector).stem,
        "title": data.get("title") or "",
        "source": source,
        **(task_guidance if source == "task" else {}),
    }


def _atom(root: Path, selector: str) -> dict[str, Any] | None:
    found = _doc(root, selector)
    if found is None:
        return None
    data, _, _ = found
    if not data.get("id") and not data.get("title"):
        return None
    return {
        "id": data.get("id") or Path(selector).stem,
        "title": data.get("title") or "",
        "question": data.get("five_wh_one_plus") or "",
        "answer": data.get("answer") or "",
    }


def _board(root: Path) -> tuple[dict[str, Any], str]:
    rows = [row for row in indexed_documents(_store(root)) if row["path"] == BOARD.as_posix()]
    if not rows:
        raise OperationError(f"No desk board at {root / BOARD}; run 'deskops init' first.")
    row = rows[0]
    return read(root, f"{row['model']}:{row['name']}"), row["path"]


def _node_target(edge: Any) -> str:
    target = str(getattr(edge, "target", "") or "")
    return target.rsplit(":", 1)[-1]


def _gates(root: Path, row: dict[str, str], node: str) -> list[dict[str, Any]]:
    from sldb.api import edges_from

    gates: list[dict[str, Any]] = []
    seen: set[str] = set()
    for edge in edges_from(_store(root), f"RitualDoc:{node}"):
        relation = str(edge.relation or "")
        if not relation.startswith("task_") or relation in seen:
            continue
        seen.add(relation)
        holds, findings, target = False, [], _node_target(edge)
        try:
            taken = take_transition(
                _store(root), f"{row['model']}:{row['name']}", relation=relation,
                pythonpath=str(root), dry_run=True,
            )
            holds = bool(taken.taken)
            target = taken.target or target
            findings = [dict(item) for item in (taken.findings or [])]
        except Exception as exc:  # noqa: BLE001 - a gate that cannot evaluate is closed
            findings = [{"code": "gate-unavailable", "message": str(exc)}]
        gates.append({
            "relation_type": relation,
            "target": target,
            "condition": str((edge.metadata or {}).get("condition") or ""),
            "holds": holds,
            "findings": findings,
        })
    return gates


def _evidence_entry(kind: str, items: list[str], *, at_closeout: bool) -> dict[str, Any]:
    """One closeout evidence gate as the board shows it: state, items and findings."""
    if items:
        return {"gate": kind, "state": "holds", "evidence": items, "findings": []}
    state = "failing" if at_closeout else "pending"
    return {
        "gate": kind,
        "state": state,
        "evidence": items,
        "findings": [{"code": "missing-evidence", "message": f"no {kind} evidence"}],
    }


def _closeout(root: Path, data: dict[str, Any]) -> dict[str, Any]:
    floor = _declared_floor(str(data.get("task_type") or "task.code"))
    extras = [str(item) for item in (data.get("closeout_evidence") or []) if str(item) not in floor]
    declared = _order_kinds([*floor, *extras])
    found = _evidence_found(root, data, declared)
    found_kinds = [kind for kind in declared if found.get(kind)]
    at_closeout = str(data.get("current_node") or "") == "ritual-closeout"
    return {
        "ok": all(found.get(kind) for kind in floor),
        "declared": declared,
        "found": found_kinds,
        "summary": f"declared {', '.join(declared) or 'nothing'}; found {', '.join(found_kinds) or 'nothing'}",
        "implicit_code": not bool(data.get("closeout_evidence")),
        "alerts": [],
        "evidence": [_evidence_entry(kind, found.get(kind, []), at_closeout=at_closeout) for kind in declared],
    }


def _tag_value(tags: list[str], namespace: str) -> str | None:
    """The value of the first ``namespace:value`` tag (None when no tag carries it)."""
    prefix = f"{namespace}:"
    return next((tag.split(":", 1)[1] for tag in tags if tag.startswith(prefix)), None)


def _card_pills(
    root: Path, data: dict[str, Any], board_pills: list[dict[str, Any]] | None
) -> list[dict[str, Any]]:
    """The task's pills topped up with the board's (task pills win duplicates)."""
    pills = [pill for item in _effective(root, data, "pills") if (pill := _pill(root, item, "task"))]
    for pill in board_pills or []:
        if not any(item["id"] == pill["id"] for item in pills):
            pills.append(pill)
    return pills


def _card(root: Path, row: dict[str, str], board_pills: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    data = read(root, f"{row['model']}:{row['name']}")
    tags = _effective(root, data, "tags")
    node = str(data.get("current_node") or "")
    gates = _gates(root, row, node)
    atoms = [atom for item in _effective(root, data, "atoms") if (atom := _atom(root, item))]
    return {
        "id": data.get("id") or row["name"],
        "title": data.get("title") or "",
        "status": data.get("status") or "",
        "task_type": data.get("task_type") or "",
        "current_node": node,
        "tags": tags,
        "owner": _tag_value(tags, "owner"),
        "host": _tag_value(tags, "host"),
        "path": row["path"],
        "gates": gates,
        "gates_holding": sum(1 for gate in gates if gate["holds"]),
        "gates_total": len(gates),
        "closeout": _closeout(root, data),
        "pills": _card_pills(root, data, board_pills),
        "atoms": atoms,
    }


def _ritual(root: Path, node: str) -> tuple[dict[str, Any], str]:
    try:
        row = resolve(root, node)
        return read(root, f"{row['model']}:{row['name']}"), row["path"]
    except Exception:  # noqa: BLE001
        return {}, ""


def _board_cards(
    root: Path, board_pills: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Every board task as a card; unreadable tasks become errors, not crashes."""
    cards: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for row in _task_rows(root):
        try:
            cards.append(_card(root, row, board_pills))
        except Exception as exc:  # noqa: BLE001
            errors.append({"reference": row["path"], "cause": str(exc)})
    return cards, errors


def _cards_at(cards: list[dict[str, Any]], node: str) -> list[dict[str, Any]]:
    return [card for card in cards if card["current_node"] == node]


def _board_columns(
    root: Path, cards: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], dict[str, int], list[dict[str, str]]]:
    """Lifecycle columns plus one column per off-lifecycle node (reported as errors)."""
    by_node = {node: 0 for node in NODES}
    columns: list[dict[str, Any]] = []
    for node in NODES:
        ritual, _ritual_path = _ritual(root, node)
        mine = _cards_at(cards, node)
        by_node[node] = len(mine)
        columns.append({
            "node": node,
            "phase": node.removeprefix("ritual-"),
            "purpose": ritual.get("purpose") or ritual.get("trigger") or "",
            "in_lifecycle": True,
            "count": len(mine),
            "tasks": mine,
        })
    errors: list[dict[str, str]] = []
    off_lifecycle = sorted({card["current_node"] for card in cards if card["current_node"] not in NODES})
    for node in off_lifecycle:
        mine = _cards_at(cards, node)
        columns.append({
            "node": node, "phase": node, "purpose": "", "in_lifecycle": False,
            "count": len(mine), "tasks": mine,
        })
        errors.append({"reference": node, "cause": "task node is not in the task lifecycle"})
    return columns, by_node, errors


def _phase_task_entry(root: Path, task_id: str) -> tuple[dict[str, Any], dict[str, str] | None]:
    """One phase task as a row; an unresolvable id becomes a stub plus an error."""
    try:
        row = _task_row(str(root), task_id)
        data = read(str(root), f"{row['model']}:{row['name']}")
    except Exception as exc:  # noqa: BLE001
        return {"id": task_id, "complete": False}, {
            "reference": task_id, "cause": f"phase task does not resolve: {exc}"
        }
    return {
        "id": data.get("id") or row["name"],
        "title": data.get("title") or "",
        "status": data.get("status") or "",
        "current_node": data.get("current_node") or "",
        "complete": data.get("status") == "closed" or data.get("current_node") == "complete",
    }, None


def _phase_row(
    root: Path, phase: dict[str, Any], cards: list[dict[str, Any]]
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """One board phase with its tasks (declared ids plus tasks carrying its phase)."""
    ids = list(phase.get("tasks") or [])
    ids += [
        card["id"] for card in cards
        if card["current_node"] and _task_phase(root, card["id"]) == phase.get("id")
    ]
    tasks: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for task_id in dict.fromkeys(ids):
        entry, error = _phase_task_entry(root, task_id)
        tasks.append(entry)
        if error is not None:
            errors.append(error)
    return {
        "id": phase.get("id") or "",
        "complete": all(task.get("complete") for task in tasks),
        "tasks": tasks,
        "integration": phase.get("integration") or {"validation": [], "closing_commit": None},
    }, errors


def _board_phases(
    root: Path, board: dict[str, Any], cards: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    rows: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for phase in board.get("phases") or []:
        mapping = phase if isinstance(phase, dict) else phase.model_dump()
        row, phase_errors = _phase_row(root, mapping, cards)
        rows.append(row)
        errors.extend(phase_errors)
    return rows, errors


@_operation(cli=("view", "board"))
def view_board(*, root: str = ".") -> dict[str, Any]:
    """Board columns with task cards, gates, closeout preview, pills and phases."""
    root_path = Path(root).resolve()
    board, board_path = _board(root_path)
    board_pills = [pill for item in board.get("pills") or [] if (pill := _pill(root_path, str(item), "board"))]
    cards, errors = _board_cards(root_path, board_pills)
    columns, by_node, column_errors = _board_columns(root_path, cards)
    errors += column_errors
    phases, phase_errors = _board_phases(root_path, board, cards)
    errors += phase_errors
    return {
        "view": "board", "contract": CONTRACT, "root": str(root_path),
        "board": {"path": board_path, "pills": board_pills},
        "columns": columns,
        "counts": {
            "tasks": len(cards), "by_node": by_node,
            "gates_holding": sum(card["gates_holding"] for card in cards),
            "gates_total": sum(card["gates_total"] for card in cards),
        },
        "phases": phases, "errors": errors,
    }


def _task_phase(root: Path, task_id: str) -> str:
    try:
        row = _task_row(str(root), task_id)
        return str(read(root, f"{row['model']}:{row['name']}").get("phase") or "")
    except Exception:  # noqa: BLE001
        return ""


def _receipts(root: Path, row: dict[str, str], task_id: str) -> list[dict[str, Any]]:
    receipts = []
    needle = f"doc:{row['model']}:{task_id}"
    for item in indexed_documents(_store(root)):
        if item["model"] != "ReviewDoc":
            continue
        data = read(root, f"{item['model']}:{item['name']}")
        subject = str(data.get("subject") or "")
        if not subject.startswith(needle):
            continue
        anchor = "intact"
        if "@sha256:" in subject:
            pinned = subject.rsplit("@sha256:", 1)[1]
            digest = hashlib.sha256((root / row["path"]).read_bytes()).hexdigest()
            anchor = "intact" if pinned == digest else "changed"
        receipts.append({
            "id": data.get("id") or item["name"], "kind": data.get("kind") or "",
            "verdict": data.get("verdict") or "", "anchor_state": anchor,
            "created_at": data.get("created_at") or "",
        })
    return sorted(receipts, key=lambda item: (item["created_at"], item["id"]))


def _revision(root: Path, row: dict[str, str], data: dict[str, Any]) -> str:
    paths = [root / row["path"], root / BOARD]
    for field in ("pills", "atoms"):
        for selector in _effective(root, data, field):
            found = _doc(root, selector)
            if found is not None:
                paths.append(found[2])
    digest = hashlib.sha256()
    for path in sorted(set(paths), key=str):
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


@_operation(cli=("view", "task"))
def view_task(task: str, *, root: str = ".") -> dict[str, Any]:
    """One task card plus its sections, next ritual, receipts and revision ETag."""
    root_path = Path(root).resolve()
    row = _task_row(str(root_path), task)
    data = read(str(root_path), f"{row['model']}:{row['name']}")
    task_id = str(data.get("id") or row["name"])
    board, _ = _board(root_path)
    board_pills = [pill for item in board.get("pills") or [] if (pill := _pill(root_path, str(item), "board"))]
    card = _card(root_path, row, board_pills)
    detail = dict(card)
    for key in ("why", "goal", "scope", "implementation_path", "done_when", "from_drawer"):
        detail[key] = data.get(key) or ""
    for key in ("validation", "references", "files", "depends_on", "inherits_from", "history"):
        if key in _INHERITED_TASK_FIELDS:
            detail[key] = _effective(root_path, data, key)
        else:
            detail[key] = list(data.get(key) or [])
    detail["on_board"] = row["path"].startswith("desk/tasks/")
    detail["receipts"] = _receipts(root_path, row, task_id)
    node = str(data.get("current_node") or "")
    ritual, ritual_path = _ritual(root_path, node)
    next_report = None
    if ritual:
        next_report = {
            "phase": node.removeprefix("ritual-"),
            "ritual": ritual_path,
            "next_actions": list(ritual.get("next_actions") or ritual.get("steps") or []),
            "advance_when": list(ritual.get("advance_when") or []),
        }
    return {
        "view": "task", "contract": CONTRACT, "root": str(root_path),
        "task": detail, "next": next_report,
        "revision": _revision(root_path, row, data), "errors": [],
    }


def _excerpt(markdown: str) -> list[str]:
    lines: list[str] = []
    for line in markdown.splitlines():
        text = line.strip()
        if not text or text.startswith("#") or re.fullmatch(r"_.*_", text):
            continue
        lines.append(text)
        if len(lines) == 3:
            break
    return lines


def _heading(markdown: str) -> str:
    return next((line[2:].strip() for line in markdown.splitlines() if line.startswith("# ")), "")


@_operation(cli=("view", "drawer"))
def view_drawer(*, root: str = ".") -> dict[str, Any]:
    """Drawer candidates with their raw markdown, excerpt and promotion command."""
    root_path = Path(root).resolve()
    tasks, errors = [], []
    folder = root_path / "desk" / "drawer" / "tasks"
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        if path.name in {"Board.md", "README.md"}:
            continue
        text = path.read_text(encoding="utf-8")
        try:
            data = dict(extract_payload(models.TaskDoc, text))
        except Exception as exc:  # noqa: BLE001
            data = {}
            errors.append({"reference": _rel(root_path, path), "cause": str(exc)})
        title = data.get("title") or _heading(text)
        rel = _rel(root_path, path)
        tasks.append({
            "id": data.get("id") or path.stem, "markdown": text, "title": title,
            "status": data.get("status") if data else None, "excerpt": _excerpt(text),
            "path": rel,
            "command": (
                f"deskops add task --root . --from-drawer {shlex.quote(rel)} --title {shlex.quote(title)}"
            ),
        })
    return {
        "view": "drawer", "contract": CONTRACT, "root": str(root_path), "count": len(tasks),
        "tasks": tasks, "errors": errors,
    }


@_operation(cli=("view", "inbox"))
def view_inbox(*, root: str = ".") -> dict[str, Any]:
    """Inbox notes with sender, target, acknowledgement and byte revision."""
    root_path = Path(root).resolve()
    notes, errors = [], []
    folder = root_path / "desk" / "inbox"
    for path in sorted(folder.glob("*.md"), reverse=True) if folder.is_dir() else []:
        raw = path.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        try:
            data = dict(extract_payload(models.InboxNoteDoc, text))
        except Exception as exc:  # noqa: BLE001
            data = {}
            errors.append({"reference": _rel(root_path, path), "cause": str(exc)})
        stamp = _STAMP.match(path.name)
        date = None
        if stamp:
            try:
                date = datetime(*map(int, stamp.groups())).isoformat()
            except ValueError:
                date = None
        notes.append({
            "id": path.stem, "path": _rel(root_path, path), "kind": data.get("kind") or "",
            "title": data.get("title") or _heading(text), "sender": data.get("sender_project"),
            "target": data.get("target_project"), "date": date,
            "status": data.get("status") or "", "acknowledged": data.get("status") == "closed",
            "acknowledged_by": data.get("acknowledged_by"), "acknowledged_at": data.get("acknowledged_at"),
            "body": data.get("body") or "", "revision": hashlib.sha256(raw).hexdigest(),
        })
    return {
        "view": "inbox", "contract": CONTRACT, "root": str(root_path), "count": len(notes),
        "open": sum(1 for note in notes if not note["acknowledged"]), "notes": notes, "errors": errors,
    }


def _workers() -> tuple[list[dict[str, Any]] | None, str | None]:
    try:
        result = subprocess.run(["herdr", "agent", "list"], capture_output=True, text=True, check=False, timeout=30)
        if result.returncode != 0:
            raise RuntimeError((result.stderr or result.stdout or "command failed").strip())
        payload = json.loads(result.stdout)
        agents = (payload.get("result") or {}).get("agents")
        if not isinstance(agents, list):
            raise RuntimeError("Herdr response is missing result.agents list")
        return [{
            "pane": agent.get("pane_id"), "kind": agent.get("agent"), "name": agent.get("name"),
            "status": agent.get("agent_status"), "cwd": agent.get("cwd"),
            "title": agent.get("terminal_title_stripped"), "workspace": agent.get("workspace_id"),
            "seq": agent.get("state_change_seq"), "focused": agent.get("focused"),
        } for agent in agents], None
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


@_operation(cli=("view", "agents"))
def view_agents(*, root: str = ".", runs: int = 20) -> dict[str, Any]:
    """Live Herdr workers and the newest runs of runs/subagents/index.jsonl."""
    root_path = Path(root).resolve()
    errors: list[dict[str, str]] = []
    workers, workers_error = _workers()
    if workers is None:
        errors.append({"reference": "runtime workers", "cause": f"Herdr runtime unavailable: {workers_error}"})
    board_ids = {row["name"] for row in _task_rows(root_path)}
    entries: list[dict[str, Any]] = []
    index = root_path / "runs" / "subagents" / "index.jsonl"
    if index.is_file():
        for number, line in enumerate(index.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
                if not isinstance(entry, dict):
                    raise ValueError("entry is not an object")
            except ValueError as exc:
                errors.append({
                    "reference": f"runs/subagents/index.jsonl:{number}",
                    "cause": f"Run index line does not parse: {exc}",
                })
                continue
            entries.append(entry)
    total = len(entries)
    recent = []
    for entry in reversed(entries[-runs:] if runs > 0 else []):
        task_id = str(entry.get("task_id") or "")
        recent.append({
            "task_id": task_id, "run_id": entry.get("run_id"), "run_dir": entry.get("run_dir"),
            "commit": entry.get("commit"), "mode": entry.get("mode"), "host": entry.get("host"),
            "outcome": entry.get("outcome"), "started_at": entry.get("started_at"),
            "on_board": task_id in board_ids,
        })
    return {
        "view": "agents", "contract": CONTRACT, "root": str(root_path),
        "workers": workers, "workers_error": workers_error,
        "live_workers": None if workers is None else len(workers),
        "runs": recent, "runs_total": total, "runs_limit": runs, "errors": errors,
    }
