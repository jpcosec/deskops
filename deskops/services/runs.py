"""The run index (``runs/subagents/index.jsonl``): register and read external runs.

Dispatch writes a RunDoc per attempt, but nothing records a run launched
outside dispatch (herdr, tmux, by hand) in the index until a closeout links
one. ``register_run`` appends that entry — task, run dir, host, mode, outcome,
start — so the run shows next to the dispatch ones. The index is a plain
versioned JSONL file: committing it (closeout already folds it into the
closing commit when the project does not ignore it) makes it readable from
any other checkout, with no ssh to the machine that ran it, which is why each
entry names its ``host``.
"""

from __future__ import annotations

import json
import re
import socket
from datetime import datetime
from datetime import timezone
from pathlib import Path
from typing import Any

from deskops.errors import UsageError

RUN_INDEX = Path("runs") / "subagents" / "index.jsonl"
RUNS_DIR = Path("runs") / "subagents"
OUTCOMES = ("in_progress", "success", "failure", "aborted")


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "run"


def _utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def read_run_index(root: Path) -> list[dict[str, Any]]:
    """Every entry of ``runs/subagents/index.jsonl`` in file order ([] when absent)."""
    index = Path(root) / RUN_INDEX
    if not index.is_file():
        return []
    entries: list[dict[str, Any]] = []
    for number, line in enumerate(index.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except ValueError as exc:
            raise UsageError(f"{RUN_INDEX.as_posix()}:{number}: run index line does not parse: {exc}") from exc
        if not isinstance(entry, dict):
            raise UsageError(f"{RUN_INDEX.as_posix()}:{number}: run index entry is not an object")
        entries.append(entry)
    return entries


def _resolve_task_id(root: Path, selector: str) -> str:
    """The canonical id of the task ``selector`` names, or a UsageError when it does not exist."""
    from deskops import doc_access

    tasks_dir = root / "desk" / "tasks"
    try:
        path = doc_access.resolve_artifact_selector(root, "artifact.task", tasks_dir, selector)
    except (FileNotFoundError, ValueError) as exc:
        raise UsageError(f"task not found: {selector}") from exc
    try:
        from deskops.models import TaskDoc

        task_id = str(doc_access.read_doc(path, TaskDoc).get("id") or "")
    except Exception:  # noqa: BLE001 - a file that does not extract still names its task by stem
        task_id = ""
    return task_id or path.stem


def _resolve_run_dir(root: Path, run_dir: str | None, task_id: str) -> Path:
    """The run evidence dir under ``runs/subagents/``, created when missing."""
    if run_dir:
        resolved = Path(run_dir)
        if not resolved.is_absolute():
            resolved = root / resolved
        resolved = resolved.resolve()
        if not resolved.is_relative_to((root / RUNS_DIR).resolve()):
            raise UsageError(f"run dir must live under runs/subagents/: {run_dir}")
    else:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        resolved = (root / RUNS_DIR / f"{stamp}-{_slug(task_id)}").resolve()
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def register_run(
    root: Path,
    *,
    task_id: str,
    run_dir: str | None = None,
    run_id: str | None = None,
    mode: str = "external",
    host: str | None = None,
    outcome: str = "in_progress",
    started_at: str | None = None,
) -> dict[str, Any]:
    """Append one external run to the index and return its entry.

    Refuses an unknown task, a run dir outside ``runs/subagents/``, an outcome
    outside the RunDoc vocabulary, and re-registering the same run id + dir.
    """
    root = Path(root).resolve()
    if outcome not in OUTCOMES:
        raise UsageError(f"unknown outcome '{outcome}': expected one of {', '.join(OUTCOMES)}")
    canonical_task = _resolve_task_id(root, task_id)
    resolved_dir = _resolve_run_dir(root, run_dir, canonical_task)
    rel_run_dir = resolved_dir.relative_to(root).as_posix()
    resolved_run_id = run_id or f"run-{resolved_dir.name}"

    entries = read_run_index(root)
    if any(entry.get("run_id") == resolved_run_id and entry.get("run_dir") == rel_run_dir for entry in entries):
        raise UsageError(f"run already registered: {resolved_run_id} ({rel_run_dir})")

    entry: dict[str, Any] = {
        "task_id": canonical_task,
        "run_id": resolved_run_id,
        "run_dir": rel_run_dir,
        "commit": None,
        "session_sha256": None,
        "mode": mode or "external",
        "host": host or socket.gethostname(),
        "outcome": outcome,
        "started_at": started_at or _utcnow(),
    }
    index = root / RUN_INDEX
    index.parent.mkdir(parents=True, exist_ok=True)
    with index.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")
    return entry


def list_runs(root: Path, *, task_id: str | None = None, host: str | None = None) -> list[dict[str, Any]]:
    """Index entries, newest first, optionally filtered by task id and/or host."""
    entries = read_run_index(Path(root))
    if task_id:
        entries = [entry for entry in entries if entry.get("task_id") == task_id]
    if host:
        entries = [entry for entry in entries if entry.get("host") == host]
    return list(reversed(entries))
