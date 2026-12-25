"""R5 drawer: removing deferred entries."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from ..documents import address, read
from ..models import TaskDoc
from ._comun import (
    _create_doc,
    _delete_doc,
    _frontmatter,
    _inbound,
    _rel,
    _slug,
    _split,
    _store_tx,
    _validated,
)
from .interface import OperationError, _operation
from .mensajes import _note_payload, _resolve_note, check_note_version


def _drawer_files(drawer: Path) -> list[Path]:
    """Every selectable drawer entry: ``.md`` files plus ``.yml``/``.yaml`` outside ``plans/``."""
    plans = drawer / "plans"
    found = []
    for path in drawer.rglob("*"):
        if not path.is_file() or path.name in {"README.md", "Board.md"}:
            continue
        if path.suffix == ".md" or (path.suffix in {".yml", ".yaml"} and plans not in path.parents):
            found.append(path)
    return sorted(found)


def _resolve_drawer_file(drawer: Path, selector: str) -> Path:
    """The drawer file: an explicit path under it, an exact name/stem, or a unique fragment."""
    direct = Path(selector)
    direct = direct if direct.is_absolute() else drawer.parent.parent / direct
    if direct.is_file():
        resolved = direct.resolve()
        if drawer.resolve() in resolved.parents:
            return resolved
        raise OperationError(f"--from-drawer must point inside desk/drawer/: {selector}")
    if not drawer.is_dir():
        raise OperationError(f"No drawer found at {drawer}")
    exact, fuzzy = _split(_drawer_files(drawer), selector, fragment=True)
    matches = exact or fuzzy
    if not matches:
        raise OperationError(f"No drawer file matches '{selector}'")
    if len(matches) > 1:
        raise OperationError(
            f"Ambiguous drawer selector '{selector}': " + ", ".join(str(p.relative_to(drawer)) for p in matches)
        )
    return matches[0].resolve()


def _direct_plan_dir(plans: Path, direct: Path) -> Path | None:
    """``direct`` when it is a directory directly under ``plans``, else None."""
    resolved = direct.resolve()
    return resolved if resolved.parent == plans.resolve() else None


def _resolve_plan_dir(drawer: Path, selector: str, *, by_name: bool = True) -> Path | None:
    """The ``desk/drawer/plans/<plan>/`` directory named by a path or a plan name."""
    plans = drawer / "plans"
    if not plans.is_dir():
        return None
    direct = Path(selector)
    if not direct.is_absolute():
        direct = drawer.parent.parent / direct
    if direct.is_dir():
        return _direct_plan_dir(plans, direct)
    if not by_name:
        return None
    dirs = sorted(path for path in plans.iterdir() if path.is_dir())
    exact = [path for path in dirs if path.name == selector]
    matches = exact or [path for path in dirs if selector.lower() in path.name.lower()]
    if len(matches) > 1:
        raise OperationError(
            f"Ambiguous drawer plan selector '{selector}': " + ", ".join(path.name for path in matches)
        )
    return matches[0].resolve() if matches else None


def _tasks_recording(root: Path, rel: str) -> list[str]:
    """Active task ids in ``desk/tasks/`` whose ``from_drawer`` points at ``rel``."""
    tasks = root / "desk" / "tasks"
    owners = []
    for path in sorted(tasks.glob("task-*.md")) if tasks.is_dir() else []:
        try:
            payload = _frontmatter(path)
        except (OSError, ValueError):
            continue
        if str(payload.get("from_drawer") or "").split("@", 1)[0] == rel:
            owners.append(str(payload.get("id") or path.stem))
    return owners


def _without_bullets(text: str, stem: str) -> str:
    """``text`` without every line that starts with ``- `<stem>` ``."""
    prefix = f"- `{stem}` "
    return "".join(line for line in text.splitlines(keepends=True) if not line.startswith(prefix))


def _strip_board_bullets(root: Path, board: Path, stem: str) -> bool:
    """Drop the drawer board bullets naming ``stem``; whether the board changed."""
    if not board.exists():
        return False
    original = board.read_text(encoding="utf-8")
    updated = _without_bullets(original, stem)
    if updated == original:
        return False
    with _store_tx(root) as tx:
        if tx is not None:
            tx.record(_rel(root, board))
        board.write_text(updated, encoding="utf-8")
    return True


def _delete_tree(root: Path, directory: Path) -> str:
    """Delete every file under ``directory`` (tracked ones through the store), then the folders."""
    for path in sorted(p for p in directory.rglob("*") if p.is_file()):
        _delete_doc(root, path)
    for folder in sorted((p for p in directory.rglob("*") if p.is_dir()), reverse=True):
        folder.rmdir()
    directory.rmdir()
    return _rel(root, directory)


def _remove_issue_assets(root: Path, source: Path) -> str | None:
    """Remove ``desk/drawer/issues/assets/<stem>/`` when nothing else mentions it."""
    issues = (root / "desk" / "drawer" / "issues").resolve()
    if source.parent != issues:
        return None
    assets = issues / "assets" / source.stem
    if not assets.is_dir():
        return None
    needle = f"assets/{assets.name}/"
    skip = {source.resolve(), (root / "desk" / "drawer" / "tasks" / "Board.md").resolve()}
    for path in (root / "desk").rglob("*"):
        if not path.is_file() or path.suffix not in {".md", ".yml", ".yaml"} or path.resolve() in skip:
            continue
        if assets.resolve() in path.resolve().parents:
            continue
        try:
            if needle in path.read_text(encoding="utf-8"):
                return None
        except (OSError, UnicodeDecodeError):
            continue
    return _delete_tree(root, assets.resolve())


def _resolve_drawer_target(drawer: Path, selector: str) -> tuple[Path | None, Path | None]:
    """(plan dir, file) for ``selector``: a plan path first, else a file, else a plan name."""
    plan = _resolve_plan_dir(drawer, selector, by_name=False)
    if plan is not None:
        return plan, None
    try:
        return None, _resolve_drawer_file(drawer, selector)
    except OperationError as exc:
        plan = _resolve_plan_dir(drawer, selector)
        if plan is None:
            raise exc
        return plan, None


def _remove_drawer_entry(root: Path, board: Path, source: Path, force: bool) -> tuple[list[str], str, bool, list[str]]:
    """Delete one drawer file (plus orphaned issue assets); (report, rel, board changed, dangling)."""
    rel = _rel(root, source)
    if not force and (owners := _tasks_recording(root, rel)):
        raise OperationError(
            f"refusing to remove {rel}: task records it in from_drawer ({', '.join(owners)}). "
            "Use --force to remove it anyway."
        )
    board_changed = _strip_board_bullets(root, board, source.stem)
    dangling = [loc for loc in _inbound(root, source) if not loc.endswith("(from_drawer)")]
    _delete_doc(root, source)
    messages = [f"Removed drawer entry {rel}"]
    if removed_assets := _remove_issue_assets(root, source):
        messages.append(f"Removed its assets {removed_assets}")
    return messages, rel, board_changed, dangling


def _dangling_lines(rel: str, dangling: list[str]) -> list[str]:
    """One alert per holder left referencing the removed ``rel``."""
    seen: dict[str, None] = {}
    for location in dangling:
        holder = location.split(" (", 1)[0].rsplit(":", 1)[0] if ":" in location.split(" (", 1)[0] else location
        seen.setdefault(holder if " (" not in location else location.split(" (", 1)[0])
    return [f"alert: {rel} still referenced by {holder}" for holder in seen]


@_operation(writes=True, cli=("drawer", "remove"))
def drawer_remove(
    selector: str, *, force: bool = False, reason: str = "", ref: list[str] | None = None, root: str = "."
) -> list[str]:
    """Remove one drawer entry: a plan directory, an issue with its assets, or a file.

    A plan path (or plan directory name) removes the whole ``desk/drawer/plans/<plan>/`` tree
    and its board bullets. A drawer file selector may be an explicit path inside the drawer,
    an exact filename or stem (``.md``, or ``.yml``/``.yaml`` outside ``plans/``), or a
    unique fragment; it is deleted with its board bullets, its orphaned
    ``desk/drawer/issues/assets/<stem>/`` directory when no other desk document mentions its
    assets, and, when a task records it in ``from_drawer``, only with ``force``. All changes
    happen in the store transaction. Returns report lines, appending trimmed ``reason`` and
    ``refs`` lines when given and ``alert: ... still referenced`` lines for remaining
    inbound references. Raises ``OperationError`` on ambiguous/unknown selectors or a
    refusal without ``force``.
    """
    root_path = Path(root).resolve()
    drawer = root_path / "desk" / "drawer"
    board = drawer / "tasks" / "Board.md"
    plan, source = _resolve_drawer_target(drawer, selector)
    with _store_tx(root_path):
        if plan is not None:
            rel = _rel(root_path, plan)
            board_changed = _strip_board_bullets(root_path, board, plan.name)
            _delete_tree(root_path, plan)
            messages = [f"Removed drawer plan {rel}"]
            dangling: list[str] = []
        else:
            assert source is not None
            messages, rel, board_changed, dangling = _remove_drawer_entry(root_path, board, source, force)
        if board_changed:
            messages.append(f"Removed its bullets from {_rel(root_path, board)}")
    if clean_reason := " ".join((reason or "").split()):
        messages.append(f"Reason: {clean_reason}")
    if clean_refs := [item.strip() for item in ref or [] if item.strip()]:
        messages.append(f"Refs: {', '.join(clean_refs)}")
    return [*messages, *_dangling_lines(rel, dangling)]


def _parent_task(root: str, selector: str) -> str:
    """The name of the existing task ``selector`` names ('' when blank)."""
    if not selector.strip():
        return ""
    from .interface import _task_row  # interface imports this module at load time

    return _task_row(root, selector.strip())["name"]


@_operation(writes=True, cli=("promote", "inbox-to-drawer-task"))
def promote_inbox_to_drawer_task(
    selector: str, *, title: str = "", version: str = "", inherits_from: str = "", root: str = "."
) -> dict[str, Any]:
    """Turn one inbox note into a deferred drawer task candidate and delete the note.

    ``version`` is the note's ``revision`` (sha256 of its bytes) as the caller read it.
    ``inherits_from``, when given, names an existing task the new drawer task inherits from.
    """
    root_path = Path(root).resolve()
    parent = _parent_task(root, inherits_from)
    note = _resolve_note(root_path / "desk", selector)
    check_note_version(note, version)
    payload, text = _note_payload(note)
    note_title = (title or str(payload.get("title") or "") or note.stem).strip()
    task_id = f"task-{_slug(note_title, fallback='task')}"
    rel = f"desk/drawer/tasks/{task_id}.md"
    source = _rel(root_path, note)
    data = _validated(
        TaskDoc,
        {
            "id": task_id,
            "title": note_title,
            "status": "deferred",
            "why": f"Promoted from the inbox note `{source}`.",
            "goal": f"Triage and resolve the inbox message promoted from `{source}`.",
            "scope": str(payload.get("body") or text).strip() or "No additional detail provided.",
            "implementation_path": "To be defined when the task is promoted.",
            "validation": [],
            "done_when": "The message is resolved, answered, or promoted into active work.",
            "tags": ["source:inbox"],
            **({"inherits_from": [parent]} if parent else {}),
        },
    )
    with _store_tx(root_path):
        _create_doc(root_path, TaskDoc, f"drawer-{task_id}", data, rel)
        _delete_doc(root_path, note)
    return {
        "id": task_id,
        "path": rel,
        "title": note_title,
        "status": "deferred",
        "source": source,
        "source_deleted": True,
    }


@_operation(cli=("origin",))
def origin(task: str, *, root: str = ".") -> dict[str, str]:
    """Where a task came from: the drawer document it was authored from, read from git at the
    commit its ``from_drawer`` pointer records (the document itself is deleted)."""
    from .interface import _task_row

    row = _task_row(root, task)
    pointer = str(read(root, address(row["model"], row["name"])).get("from_drawer") or "")
    path, _, commit = pointer.partition("@")
    if not path or not commit:
        return {"path": path, "commit": commit, "text": ""}
    shown = subprocess.run(
        ["git", "show", f"{commit}:{path}"], cwd=Path(root).resolve(), capture_output=True, text=True
    )
    return {"path": path, "commit": commit, "text": shown.stdout if shown.returncode == 0 else ""}
