"""R5 drawer and issues: removing deferred entries and closing issue files."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Literal

from sldb.api import frontmatter_mapping

from ._comun import (
    _delete_doc,
    _frontmatter,
    _inbound,
    _rel,
    _select_file,
    _split,
    _store_tx,
    _tracked_map,
    _write_file,
)
from .interface import OperationError, _operation

_KNOWN_STATUSES = frozenset(
    {"open", "closed", "resolved", "done", "fixed", "verified", "implemented", "wontfix", "blocked", "pending", "wip",
     "in-progress", "in_progress", "archived"}
)
_CLOSED_STATUSES = frozenset({"closed", "resolved", "done", "fixed", "verified", "implemented", "wontfix", "archived"})
_FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)
_STATUS_SECTION_RE = re.compile(r"(?m)^##[ \t]+Status[ \t]*\r?\n")
_STATUS_LINE_RE = re.compile(r"(?m)^Status:[ \t]*(.*)$", re.IGNORECASE)
_HEADING_RE = re.compile(r"(?m)^#{1,2}[ \t]+\S")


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
        if payload.get("from_drawer") == rel:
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


def _remove_drawer_entry(
    root: Path, board: Path, source: Path, force: bool
) -> tuple[list[str], str, bool, list[str]]:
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
    """Remove one drawer entry (a file, an issue with its assets, or a whole plan directory)."""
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
    if (clean_reason := " ".join((reason or "").split())):
        messages.append(f"Reason: {clean_reason}")
    if clean_refs := [item.strip() for item in ref or [] if item.strip()]:
        messages.append(f"Refs: {', '.join(clean_refs)}")
    return [*messages, *_dangling_lines(rel, dangling)]


def _body_offset(text: str) -> int:
    """Where the body starts: after the frontmatter block, or 0 without one."""
    match = _FRONTMATTER_RE.match(text)
    return match.end() if match is not None else 0


def _normalize_status(value: object) -> str | None:
    if value is None:
        return None
    token = str(value).strip().strip("\"'").split()
    if not token:
        return None
    word = token[0].strip().lower().rstrip(":")
    return word if word in _KNOWN_STATUSES else None


def _issue_status(text: str) -> str | None:
    """The normalized status word: frontmatter ``status:``, ``## Status``, or a ``Status:`` line."""
    mapping = frontmatter_mapping(text) or {}
    for key, value in mapping.items():
        if str(key).lower() == "status" and (found := _normalize_status(value)) is not None:
            return found
    match = _STATUS_SECTION_RE.search(text)
    if match is not None:
        following = _HEADING_RE.search(text[match.end() :])
        body = text[match.end() : match.end() + following.start() if following is not None else len(text)]
        for line in body.splitlines():
            if line.strip():
                return _normalize_status(line)
        return None
    body = text[_body_offset(text) :]
    boundary = re.search(r"(?m)^##[ \t]+\S", body)
    for status_match in _STATUS_LINE_RE.finditer(body[: boundary.start()] if boundary is not None else body):
        if (found := _normalize_status(status_match.group(1))) is not None:
            return found
    return None


def _issue_id(text: str, path: Path) -> str:
    for key, value in (frontmatter_mapping(text) or {}).items():
        if str(key).lower() == "id" and str(value).strip():
            return str(value).strip()
    for line in text.splitlines():
        if match := re.match(r"^ID:[ \t]*(\S+)", line):
            return match.group(1).strip()
    return path.stem


def _issue_title(text: str) -> str:
    for key, value in (frontmatter_mapping(text) or {}).items():
        if str(key).lower() == "title" and str(value).strip():
            return str(value).strip()
    match = re.search(r"(?m)^#[ \t]+(.+?)[ \t]*$", text)
    return match.group(1).strip() if match is not None else ""


def _read_issue(root: Path, path: Path) -> tuple[str, str, str]:
    """``(id, status, title)`` of one issue; an unreadable status names the file."""
    text = path.read_text(encoding="utf-8")
    status = _issue_status(text)
    if status is None:
        raise OperationError(
            f"No recognizable status in issue file {_rel(root, path)}; "
            "expected frontmatter 'status:', a '## Status' section, or a 'Status:' line."
        )
    return _issue_id(text, path), status, _issue_title(text)


def _set_issue_status(text: str) -> str:
    """Set every status representation present in ``text`` to ``closed``."""
    if (match := _FRONTMATTER_RE.match(text)) is not None:
        block, count = re.subn(r"(?mi)^(status:[ \t]*).*$", r"\g<1>closed", match.group(1), count=1)
        if count:
            text = text[: match.start(1)] + block + text[match.end(1) :]
    if (match := _STATUS_SECTION_RE.search(text)) is not None:
        following = _HEADING_RE.search(text[match.end() :])
        end = match.end() + following.start() if following is not None else len(text)
        lines = text[match.end() : end].splitlines(keepends=True)
        for index, line in enumerate(lines):
            if line.strip():
                lines[index] = "closed" + line[len(line.rstrip("\r\n")) :]
                break
        text = text[: match.end()] + "".join(lines) + text[end:]
    offset = _body_offset(text)
    body = text[offset:]
    boundary = re.search(r"(?m)^##[ \t]+\S", body)
    limit = boundary.start() if boundary is not None else len(body)
    region, count = re.subn(r"(?mi)^(status:[ \t]*).*$", r"\g<1>closed", body[:limit], count=1)
    return text[:offset] + region + body[limit:] if count else text


def _append_resolution(text: str, reason: str, refs: list[str], today: str) -> str:
    block = ["## Resolution", "", f"Closed: {today}", f"Reason: {reason}", f"Refs: {', '.join(refs)}"]
    if text and not text.endswith("\n"):
        text += "\n"
    if text and not text.endswith("\n\n"):
        text += "\n"
    return text + "\n".join(block) + "\n"


@_operation(cli=("issue", "list"))
def issue_list(*, status: Literal["open", "closed", "all"] = "all", root: str = ".") -> list[str]:
    """List desk issues with id, status and title."""
    root_path = Path(root).resolve()
    desk = root_path / "desk"
    paths: list[Path] = []
    for directory in (desk / "issues", desk / "drawer" / "issues"):
        if directory.is_dir():
            paths.extend(directory.rglob("issue-*.md"))
    records = [_read_issue(root_path, path) for path in sorted(set(paths))]
    if status != "all":
        closed = status == "closed"
        records = [record for record in records if (record[1] in _CLOSED_STATUSES) == closed]
    if not records:
        return ["No issues found."]
    return [f"{issue_id} | {issue_status} | {title}" for issue_id, issue_status, title in records]


@_operation(writes=True, cli=("issue", "close"))
def issue_close(
    selector: str, *, reason: str, ref: list[str] | None = None, force: bool = False, root: str = "."
) -> list[str]:
    """Close one issue with its reason, keeping the file as the trace."""
    root_path = Path(root).resolve()
    desk = root_path / "desk"
    path = _select_file([desk / "issues", desk / "drawer" / "issues"], "issue-*.md", selector, "issue")
    issue_id, status, _ = _read_issue(root_path, path)
    if status in _CLOSED_STATUSES and not force:
        raise OperationError(
            f"Issue {issue_id} is already closed ({status}): {_rel(root_path, path)}. Use --force to close it again."
        )
    why = " ".join((reason or "").split())
    if not why:
        raise OperationError("Closing an issue needs a non-empty --reason.")
    refs = [str(item).strip() for item in ref or [] if str(item).strip()]
    updated = _append_resolution(
        _set_issue_status(path.read_text(encoding="utf-8")), why, refs, date.today().isoformat()
    )
    rel = _rel(root_path, path)
    with _store_tx(root_path) as tx:
        if tx is not None and rel in (tracked := _tracked_map(root_path)):
            model, name = tracked[rel]
            tx.untrack(name)
            _write_file(path, updated)
            tx.track(rel, model, name)
        else:
            if tx is not None:
                tx.record(rel)
            _write_file(path, updated)
    return [f"Closed issue {issue_id}", f"Path: {path}"]
