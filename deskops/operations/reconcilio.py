"""``deskops reconcile``: open tasks whose commit is already integrated.

A task closes when its change is integrated (closing deletes it from desk/tasks). A task still
there whose id is the ``Task-Id`` trailer of a commit on the integration branch is pending
closeout, not pending work. Reads the local ref as it is; it does not fetch.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from sldb.api import indexed_documents

from ..documents import is_task_model
from .interface import OperationError, _operation, _store


def _branch_ref(root: Path, branch: str | None) -> str:
    if branch:
        return branch
    upstream = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"],
        capture_output=True,
        text=True,
        check=False,
    )
    return upstream.stdout.strip() if upstream.returncode == 0 and upstream.stdout.strip() else "HEAD"


_FORMAT = "%H%x1f%s%x1f%(trailers:key=Task-Id,valueonly,separator=%x2c)%x1e"


def _integrated_task_ids(root: Path, ref: str) -> dict[str, dict[str, str]]:
    """Task id -> its most recent commit on ``ref`` that carries it as ``Task-Id``."""
    log = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "log",
            ref,
            "--format=%H%x1f%s%x1f%(trailers:key=Task-Id,valueonly,separator=%x2c)%x1e",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if log.returncode != 0:
        raise OperationError(f"git log {ref} failed: {log.stderr.strip()}", fix="reconcile --branch <ref>")
    found: dict[str, dict[str, str]] = {}
    for record in log.stdout.split("\x1e"):
        parts = record.strip("\n").split("\x1f")
        if len(parts) != 3:
            continue
        sha, subject, ids = parts
        for task_id in (item.strip() for item in ids.split(",")):
            if task_id and task_id not in found:
                found[task_id] = {"sha": sha[:9], "subject": subject}
    return found


def integrated_open_tasks(root: Path, branch: str | None = None) -> list[dict[str, str]]:
    ref = _branch_ref(root, branch)
    commits = _integrated_task_ids(root, ref)
    rows = indexed_documents(_store(str(root)))
    open_ids = sorted(
        row["name"] for row in rows if row["path"].startswith("desk/tasks/") and is_task_model(str(root), row["model"])
    )
    return [{"task": task_id, **commits[task_id]} for task_id in open_ids if task_id in commits]


@_operation(cli=("reconcile",))
def reconcile(*, root: str = ".", branch: str | None = None) -> dict[str, Any]:
    """Open tasks (still in desk/tasks) whose id is the ``Task-Id`` of a commit on the integration
    branch: ``branch``, else HEAD's upstream, else HEAD. Each is closed with ``closeout commit``."""
    root_path = Path(root).resolve()
    ref = _branch_ref(root_path, branch)
    return {"branch": ref, "integrated": integrated_open_tasks(root_path, branch)}


def _reconcile_check(root: Path) -> tuple[list[str], list[str], list[str]]:
    """Alert, not error: integrated tasks wait for their closeout."""
    if not (root / ".git").exists():
        return [], [], []
    try:
        pending = integrated_open_tasks(root)
    except OperationError:
        return [], [], []
    if not pending:
        return [], [], []
    ids = ", ".join(item["task"] for item in pending)
    return [], [f"{len(pending)} tareas integradas sin cerrar: {ids}"], []
