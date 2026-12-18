"""C4 `desk prune`: delete the execution documents that ended, in one commit naming each and why.

Which models are execution documents, and when each ends, is the spec's (desk/spec,
DomainEntityDoc): a ReviewDoc or a RunDoc ends when its task closed (the task document is no
longer in the store), a CommentDoc when it is resolved. A PillDoc that no open task uses is
only listed: what it knew has to reach code or an atom first, and that is a person's call.
TaskDoc and InboxNoteDoc are deleted by closeout and by ack, not here.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sldb.api import indexed_documents, normalize_address, retire_document, untrack_document

from .. import models
from ..documents import address, read
from .closeout import _commit
from .interface import OperationError, _operation, _store


def _is_task(model_name: str) -> bool:
    cls = getattr(models, model_name, None)
    return isinstance(cls, type) and issubclass(cls, models.TaskDoc)


def _subject_task(subject: str) -> str:
    """The task a receipt is about, from ``doc:<address>[@pin]``; empty when it is not a task."""
    if not subject.startswith("doc:"):
        return ""
    target = normalize_address(subject[len("doc:"):].partition("@")[0])
    return str(target.document) if _is_task(str(target.model)) else ""


def _ended(root: Path, rows: list[dict[str, str]]) -> tuple[list[tuple[dict[str, str], str]], list[str]]:
    """The ended execution documents with their reason, and the pills no open task uses."""
    open_tasks = {row["name"] for row in rows if _is_task(row["model"])}
    used_pills: set[str] = set()
    for row in rows:
        if _is_task(row["model"]):
            used_pills.update(str(pill) for pill in read(root, address(row["model"], row["name"])).get("pills") or [])
    ended: list[tuple[dict[str, str], str]] = []
    idle_pills: list[str] = []
    for row in rows:
        model = row["model"]
        if model in ("ReviewDoc", "RunDoc", "CommentDoc", "PillDoc"):
            data = read(root, address(model, row["name"])) if (root / row["path"]).is_file() else {}
        if model == "ReviewDoc":
            task = _subject_task(str(data.get("subject") or "")) if data else row["path"].split("/")[2]
            if task and task not in open_tasks:
                ended.append((row, f"su tarea {task} cerró"))
        elif model == "RunDoc":
            task = str(data.get("task_id") or "")
            if task and task not in open_tasks:
                ended.append((row, f"su tarea {task} cerró"))
        elif model == "CommentDoc" and data.get("status") == "resolved":
            ended.append((row, "se resolvió"))
        elif model == "PillDoc" and row["name"] not in used_pills:
            idle_pills.append(row["path"])
    return ended, idle_pills


@_operation(writes=True, cli=("desk", "prune"), surfaces=("cli",))
def desk_prune(*, dry_run: bool = False, root: str = ".") -> dict[str, Any]:
    """Delete the execution documents that ended (receipts and runs of closed tasks, resolved
    comments) in one commit whose body names each file and why; ``--dry-run`` only lists them.
    Pills no open task uses are listed, never deleted."""
    root_path = Path(root).resolve()
    store = _store(root_path)
    ended, idle_pills = _ended(root_path, indexed_documents(store))
    pruned = [{"path": row["path"], "reason": reason} for row, reason in ended]
    if dry_run or not ended:
        return {"pruned": pruned, "idle_pills": idle_pills, "commit": "", "dry_run": dry_run}
    for row, reason in ended:
        if (root_path / row["path"]).is_file():
            retire_document(store, row["path"], reason)
        else:  # closeout already removed the file; only the index still names it
            untrack_document(store, row["path"])
    body = "\n".join(f"{item['path']}: {item['reason']}" for item in pruned)
    try:
        commit = _commit(root_path, [*(item["path"] for item in pruned), ".sldb/store.yaml"],
                         f"desk: prune de documentos de ejecución terminados [skip ci]\n\n{body}\n")
    except OperationError as exc:
        raise OperationError(f"prune borró los documentos pero no pudo commitear: {exc}") from exc
    return {"pruned": pruned, "idle_pills": idle_pills, "commit": commit, "dry_run": False}
