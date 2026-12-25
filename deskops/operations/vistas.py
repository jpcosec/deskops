"""R6 read-only views: the `view` operation over sldb ViewDocs for a desk UI."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from sldb.api import extract_payload, frontmatter_mapping

from .. import models
from ..documents import address, read
from ._comun import _git
from ._vistas_forma import (
    _STAMP,
    CONTRACT,
    NODES,
    _board_row,
    _card,
    _column,
    _detail_sections,
    _field,
    _next_report,
    _phases,
    _pills,
    _receipt_items,
    _rel,
    _rows,
    _run,
)
from .interface import OperationError, _operation, _task_row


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


def _doc_data(model: Any, by_path: dict[str, dict[str, Any]], rel: str, text: str, errors: list[dict[str, str]]):
    """A drawer/inbox file as data: its view row's fields, else parsed (failures become errors)."""
    if rel in by_path:
        return by_path[rel]["fields"]
    try:
        return dict(extract_payload(model, text))
    except Exception as exc:  # noqa: BLE001
        errors.append({"reference": rel, "cause": str(exc)})
        return {}


def _workers() -> tuple[list[dict[str, Any]] | None, str | None]:
    try:
        result = subprocess.run(["herdr", "agent", "list"], capture_output=True, text=True, check=False, timeout=30)
        if result.returncode != 0:
            raise RuntimeError((result.stderr or result.stdout or "command failed").strip())
        payload = json.loads(result.stdout)
        agents = (payload.get("result") or {}).get("agents")
        if not isinstance(agents, list):
            raise RuntimeError("Herdr response is missing result.agents list")
        return [
            {
                "pane": agent.get("pane_id"),
                "kind": agent.get("agent"),
                "name": agent.get("name"),
                "status": agent.get("agent_status"),
                "cwd": agent.get("cwd"),
                "title": agent.get("terminal_title_stripped"),
                "workspace": agent.get("workspace_id"),
                "seq": agent.get("state_change_seq"),
                "focused": agent.get("focused"),
            }
            for agent in agents
        ], None
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def _board_view(root_path: Path) -> dict[str, Any]:
    """Board columns with task cards, gates, closeout preview, pills and phases."""
    result = _run(root_path, "board")
    board = _board_row(result, root_path)
    rituals = {row["name"]: row for row in _rows(result, "rituals")}
    groups = {group["value"] or "": group["rows"] for group in result["sections"]["tasks"]["groups"]}
    errors: list[dict[str, str]] = list(board.get("errors") or [])
    nodes = [*NODES, *sorted(set(groups) - set(NODES))]
    columns = [_column(node, groups.get(node, []), root_path, rituals, errors) for node in nodes]
    cards = [card for column in columns for card in column["tasks"]]
    return {
        "view": "board",
        "contract": CONTRACT,
        "root": str(root_path),
        "board": {"path": board["path"], "pills": _pills(board)},
        "columns": columns,
        "counts": {
            "tasks": len(cards),
            "by_node": {column["node"]: column["count"] for column in columns if column["in_lifecycle"]},
            "gates_holding": sum(card["gates_holding"] for card in cards),
            "gates_total": sum(card["gates_total"] for card in cards),
        },
        "phases": _phases(board),
        "recent_closures": _recent_closures(root_path),
        "errors": errors,
    }


def _closed_title(root: Path, sha: str, task_id: str) -> str:
    """The title (first heading) the closed task carried in the commit before its closeout."""
    shown = _git(root, "show", f"{sha}^:desk/tasks/{task_id}.md")
    return (_heading(shown.stdout) if shown.returncode == 0 else "") or task_id


def _recent_closures(root: Path, limit: int = 10) -> list[dict[str, Any]]:
    """The newest tasks closed by ``closeout`` commits (``Task-Id`` and ``Closeout-Mode`` trailers).

    Closed tasks leave the desk, so the record is the closeout commit itself, the one source
    every closeout mode writes.
    """
    log = _git(
        root,
        "log",
        "-n",
        str(limit),
        "--grep=^Closeout-Mode: ",
        "--format=%H%x1f%aI%x1f%B%x1e",
    )
    closures = []
    for entry in log.stdout.split("\x1e") if log.returncode == 0 else []:
        parts = entry.strip().split("\x1f", 2)
        if len(parts) != 3:
            continue
        sha, date, body = parts
        trailers = dict(
            line.split(": ", 1) for line in body.splitlines() if re.match(r"^(Task-Id|Closeout-Mode): ", line)
        )
        task_id = trailers.get("Task-Id", "")
        if task_id:
            closures.append(
                {
                    "id": task_id,
                    "title": _closed_title(root, sha, task_id),
                    "date": date,
                    "commit": sha[:9],
                    "mode": trailers.get("Closeout-Mode", ""),
                }
            )
    return closures


def _task_view(task: str, root_path: Path) -> dict[str, Any]:
    """One task card plus its sections, next ritual, receipts and revision ETag."""
    row = _task_row(str(root_path), task)
    task_id = str(read(root_path, address(row["model"], row["name"])).get("id") or row["name"])
    result = _run(root_path, "task", {"id": task_id, "needle": "doc:" + address(row["model"], task_id)})
    task_rows = _rows(result, "task")
    if not task_rows:
        raise OperationError(f"Task {task_id!r} does not resolve: it is not tracked in the desk's store.")
    found = next((item for item in task_rows if item["name"] == row["name"]), task_rows[0])
    _board_row(result, root_path)
    fields = found["fields"]
    detail = _card(root_path, found)
    _detail_sections(detail, fields)
    detail["on_board"] = found["path"].startswith("desk/tasks/")
    detail["receipts"] = _receipt_items(result, root_path)
    node = str(_field(fields, "current_node"))
    next_report = _next_report(result, node)
    return {
        "view": "task",
        "contract": CONTRACT,
        "root": str(root_path),
        "task": detail,
        "next": next_report,
        "revision": str(result["revision"]),
        "errors": [],
    }


def task_revision(task: str, root_path: Path) -> str:
    """The task view's ETag: what ``advance_task`` compares a caller's ``version`` against."""
    row = _task_row(str(root_path), task)
    task_id = str(read(root_path, address(row["model"], row["name"])).get("id") or row["name"])
    return str(_run(root_path, "task", {"id": task_id, "needle": "doc:" + address(row["model"], task_id)})["revision"])


def _drawer_view(root_path: Path) -> dict[str, Any]:
    """Drawer candidates with their raw markdown, excerpt and promotion command."""
    by_path = {row["path"]: row for row in _rows(_run(root_path, "drawer"), "tasks")}
    tasks, errors = [], []
    folder = root_path / "desk" / "drawer" / "tasks"
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        if path.name in {"Board.md", "README.md"}:
            continue
        rel = _rel(root_path, path)
        text = path.read_text(encoding="utf-8")
        data = _doc_data(models.TaskDoc, by_path, rel, text, errors)
        title = data.get("title") or _heading(text)
        tasks.append(
            {
                "id": data.get("id") or path.stem,
                "markdown": text,
                "title": title,
                "status": data.get("status") if data else None,
                "excerpt": _excerpt(text),
                "path": rel,
                "command": f"deskops add task --root . --from-drawer {shlex.quote(rel)} --title {shlex.quote(title)}",
            }
        )
    return {
        "view": "drawer",
        "contract": CONTRACT,
        "root": str(root_path),
        "count": len(tasks),
        "tasks": tasks,
        "errors": errors,
    }


def note_revision(note: Path) -> str:
    """The revision the inbox view gives ``note``: its store row version, else its bytes' sha256."""
    root_path = note.resolve().parents[2]
    rel = _rel(root_path, note)
    row = next((row for row in _rows(_run(root_path, "inbox"), "notes") if row["path"] == rel), None)
    return (row or {}).get("version") or hashlib.sha256(note.read_bytes()).hexdigest()


def _inbox_view(root_path: Path) -> dict[str, Any]:
    """Inbox notes with sender, target, acknowledgement and byte revision."""
    by_path = {row["path"]: row for row in _rows(_run(root_path, "inbox"), "notes")}
    notes, errors = [], []
    folder = root_path / "desk" / "inbox"
    for path in sorted(folder.glob("*.md"), reverse=True) if folder.is_dir() else []:
        raw = path.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        rel = _rel(root_path, path)
        data = _doc_data(models.InboxNoteDoc, by_path, rel, text, errors)
        stamp = _STAMP.match(path.name)
        date = None
        if stamp:
            try:
                date = datetime(*map(int, stamp.groups())).isoformat()
            except ValueError:
                date = None
        notes.append(
            {
                "id": path.stem,
                "path": rel,
                "kind": data.get("kind") or "",
                "title": data.get("title") or _heading(text),
                "sender": data.get("sender_project"),
                "target": data.get("target_project"),
                "date": date,
                "status": data.get("status") or "",
                "acknowledged_by": data.get("acknowledged_by"),
                "acknowledged_at": data.get("acknowledged_at"),
                "body": data.get("body") or "",
                "revision": (by_path.get(rel) or {}).get("version") or hashlib.sha256(raw).hexdigest(),
            }
        )
    return {
        "view": "inbox",
        "contract": CONTRACT,
        "root": str(root_path),
        "count": len(notes),
        "open": len(notes),
        "notes": notes,
        "errors": errors,
    }


def _file_board_ids(root_path: Path) -> set[str]:
    """Task ids from the desk/tasks/ files (the board when the store view is unavailable)."""
    tasks = root_path / "desk" / "tasks"
    ids = set()
    if not tasks.is_dir():
        return ids
    for path in sorted(tasks.glob("*.md")):
        if path.name == "Board.md":
            continue
        try:
            payload = frontmatter_mapping(path.read_text(encoding="utf-8")) or {}
        except Exception:  # noqa: BLE001 - an unreadable task file does not break the view
            continue
        ids.add(str(payload.get("id") or path.stem))
    return ids


def _agents_view(root_path: Path, runs: int) -> dict[str, Any]:
    """Live Herdr workers and the newest runs of runs/subagents/index.jsonl."""
    errors: list[dict[str, str]] = []
    workers, workers_error = _workers()
    if workers is None:
        errors.append({"reference": "runtime workers", "cause": f"Herdr runtime unavailable: {workers_error}"})
    try:
        board_ids = {row["name"] for row in _rows(_run(root_path, "agents"), "tasks")}
    except Exception:  # noqa: BLE001 - without a store the board is its task files
        board_ids = _file_board_ids(root_path)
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
                errors.append(
                    {
                        "reference": f"runs/subagents/index.jsonl:{number}",
                        "cause": f"Run index line does not parse: {exc}",
                    }
                )
                continue
            entries.append(entry)
    total = len(entries)
    recent = []
    for entry in reversed(entries[-runs:] if runs > 0 else []):
        task_id = str(entry.get("task_id") or "")
        recent.append(
            {
                "task_id": task_id,
                "run_id": entry.get("run_id"),
                "run_dir": entry.get("run_dir"),
                "commit": entry.get("commit"),
                "mode": entry.get("mode"),
                "host": entry.get("host"),
                "outcome": entry.get("outcome"),
                "started_at": entry.get("started_at"),
                "on_board": task_id in board_ids,
            }
        )
    return {
        "view": "agents",
        "contract": CONTRACT,
        "root": str(root_path),
        "workers": workers,
        "workers_error": workers_error,
        "live_workers": None if workers is None else len(workers),
        "runs": recent,
        "runs_total": total,
        "runs_limit": runs,
        "errors": errors,
    }


@_operation(cli=("view",))
def view(
    vista: Literal["board", "task", "drawer", "inbox", "agents"],
    task: str = "",
    *,
    root: str = ".",
    runs: int = 20,
) -> dict[str, Any]:
    """Run a desk view for the desk UI: board, task, drawer, inbox or agents."""
    root_path = Path(root).resolve()
    if vista == "board":
        return _board_view(root_path)
    if vista == "task":
        return _task_view(task, root_path)
    if vista == "drawer":
        return _drawer_view(root_path)
    if vista == "inbox":
        return _inbox_view(root_path)
    if vista == "agents":
        return _agents_view(root_path, runs)
    raise OperationError(f"Unknown view: {vista} (board, task, drawer, inbox or agents).")
