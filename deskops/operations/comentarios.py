"""Comments on a task: ``CommentDoc`` documents written only through the sldb API."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from sldb.api import add_model, indexed_documents, is_model_registered, transaction

from ..documents import address, create, read, resolve
from .interface import OperationError, StaleVersion, _operation, _store, _task_row


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _comment_rows(root: str) -> list[dict[str, str]]:
    return [row for row in indexed_documents(_store(root)) if row["model"] == "CommentDoc"]


def _view(root: str, row: dict[str, str]) -> dict[str, Any]:
    data = read(root, address("CommentDoc", row['name']))
    revision = hashlib.sha256((Path(root).resolve() / row["path"]).read_bytes()).hexdigest()
    return {**data, "revision": revision, "path": row["path"]}


@_operation(writes=True, cli=("comment", "add"))
def comment_add(
    task: str, body: str, *, quote: str = "", field: str = "", author: str = "", root: str = "."
) -> dict[str, Any]:
    """Comment on a task: on the text ``quote`` selected in its ``field`` section, or on the whole task."""
    row = _task_row(root, task)
    text = body.strip()
    if not text:
        raise OperationError("comment add: the comment is empty")
    task_id = row["name"]
    taken = [r["name"] for r in _comment_rows(root) if r["name"].startswith(f"comment-{task_id}-")]
    number = 1 + max((int(name.rsplit("-", 1)[1]) for name in taken), default=0)
    comment_id = f"comment-{task_id}-{number}"
    payload = {
        "id": comment_id,
        "task": task_id,
        "field": field.strip(),
        "author": author.strip() or "humano",
        "created_at": _now(),
        "status": "open",
        "resolved_by": "",
        "resolved_at": "",
        "title": text.splitlines()[0][:72],
        "quote": quote.strip(),
        "body": text,
    }
    if not is_model_registered(_store(root), "CommentDoc"):  # a desk made before comments existed
        add_model(_store(root), "deskops.models:CommentDoc", pythonpath=str(Path(root).resolve()))
    (Path(root).resolve() / "desk" / "comments").mkdir(parents=True, exist_ok=True)
    created = create(root, "CommentDoc", payload, path=f"desk/comments/{comment_id}.md")
    return _view(root, created)


@_operation(cli=("comment", "list"))
def comment_list(
    *, task: str = "", status: Literal["", "open", "resolved"] = "", root: str = "."
) -> dict[str, Any]:
    """List comments, oldest first, optionally only those of one task and/or one status."""
    task_id = _task_row(root, task)["name"] if task else ""
    comments = [_view(root, row) for row in _comment_rows(root)]
    comments = [c for c in comments if (not task_id or c["task"] == task_id) and (not status or c["status"] == status)]
    comments.sort(key=lambda c: (c["created_at"], c["id"]))
    return {"comments": comments, "count": len(comments), "open": sum(c["status"] == "open" for c in comments)}


@_operation(writes=True, cli=("comment", "resolve"))
def comment_resolve(comment: str, *, by: str = "", version: str = "", root: str = ".") -> dict[str, Any]:
    """Mark one comment resolved. ``version`` is its ``revision`` as the caller read it (stale: refused)."""
    try:
        row = resolve(root, address("CommentDoc", comment))
    except LookupError as exc:
        raise OperationError(str(exc), fix="comment list") from exc
    current = _view(root, row)
    if version and current["revision"] != version:
        raise StaleVersion(f"{row['name']} changed since it was read; read it again.", fix="comment list")
    if current["status"] == "resolved":
        raise OperationError(f"{row['name']} is already resolved")
    payload = read(root, address("CommentDoc", row['name']))
    payload.update(status="resolved", resolved_by=by.strip() or "humano", resolved_at=_now())
    with transaction(_store(root)) as tx:
        tx.update(row["path"], payload)
    return _view(root, row)
