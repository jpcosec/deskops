"""Retire one obsolete desk document, leaving the reason for the commit that removes it.

Kinds with their own lifecycle keep their own verb: tasks close through closeout,
drawer entries through ``drawer remove``, atoms through ``atoms delete`` and registry
entries through ``repo remove``. Everything else under desk/ (pills, inbox notes,
steps, roles, runtimes, faq, logbook, materializations, leftover files) retires here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from sldb.api import is_record_text

from deskops.core import doc_access
from deskops.core.effects import GitRefChecker
from deskops.core.errors import DomainError
from deskops.core.references import referrers_of, rewrite_referrers

_DEDICATED_VERBS = (
    ("desk/tasks/", "deskops closeout commit|supersede|retire"),
    ("desk/drawer/", "deskops drawer remove"),
    ("desk/atoms/", "deskops atoms delete"),
    ("desk/registry/", "deskops repo remove"),
)
#: Paths `deskops doctor` and `deskops desk update` require as the desk's structure.
_REQUIRED_STRUCTURE = frozenset(
    {
        "desk/config.json",
        "desk/drawer",
        "desk/rituals/phase.md",
        "desk/tasks/Board.md",
    }
)


@dataclass(frozen=True)
class RetireResult:
    path: str
    reason: str
    refs: tuple[str, ...]
    #: The files the retired document was removed from: the Boards and tasks whose fields named it, and the
    #: drawer Board.
    boards: tuple[str, ...] = ()


def retire_document(
    root: Path,
    target: str,
    reason: str,
    refs: list[str],
    *,
    force: bool = False,
    ref_resolves=None,
    git_refs: GitRefChecker | None = None,
) -> RetireResult:
    """Delete one file under desk/ (and its store record) after checking the reason, refs and inbound links.

    The declared fields that name it (`sldb.api.referrers`: a Board's or a task's `pills`) lose that
    entry in the same transaction that deletes it, so a failure leaves every file as it was. A
    mention in prose is never rewritten: it refuses the retirement unless `force` is given.
    """
    root = root.resolve()
    path, relative = _retire_target(root, target)
    closed_issue = _is_retirable_drawer_issue(path, relative) or _is_orphan_issue_asset(root, relative)
    _check_dedicated_verb(relative, closed_issue)
    if relative in _REQUIRED_STRUCTURE:
        raise DomainError(
            f"{relative} is required desk structure: `deskops doctor` repairs it, so it cannot be retired."
        )
    if not path.is_file():
        raise DomainError(f"{relative} is not a file under desk/")
    reason, clean_refs = _validated_reason_refs(root, reason, refs, ref_resolves, git_refs)
    drawer_board = root / "desk" / "drawer" / "tasks" / "Board.md"
    unrouted_drawer = (
        closed_issue and drawer_board.is_file() and _drawer_bullets_removed(drawer_board, path.stem) is not None
    )
    if not force:
        _check_prose_referrers(root, path, relative, drawer_board if unrouted_drawer else None)
    return _perform_retirement(root, path, relative, reason, clean_refs, drawer_board, unrouted_drawer)


def _retire_target(root: Path, target: str) -> tuple[Path, str]:
    path = Path(target)
    path = (path if path.is_absolute() else root / path).resolve()
    try:
        relative = path.relative_to(root).as_posix()
    except ValueError as exc:
        raise DomainError(f"{target} is not inside {root}") from exc
    if not relative.startswith("desk/"):
        raise DomainError(f"{relative} is not a file under desk/")
    return path, relative


def _check_dedicated_verb(relative: str, closed_issue: bool) -> None:
    for prefix, verb in _DEDICATED_VERBS:
        if relative.startswith(prefix) and not closed_issue:
            if relative.startswith("desk/drawer/issues/"):
                verb = "deskops issue close (open issues), then deskops retire"
            raise DomainError(f"{relative} has its own retirement verb: use `{verb}`.")


def _validated_reason_refs(root, reason, refs, ref_resolves, git_refs) -> tuple[str, tuple[str, ...]]:
    reason = " ".join(reason.split())
    if not reason:
        raise DomainError("--reason must not be empty.")
    clean_refs = tuple(ref.strip() for ref in refs if ref.strip())
    if not clean_refs:
        raise DomainError("Give at least one --ref: the commit or file that replaces or resolves this document.")
    unresolved = [ref for ref in clean_refs if not _ref_resolves(root, ref, ref_resolves, git_refs)]
    if unresolved:
        raise DomainError(f"Unresolvable --ref: {', '.join(unresolved)} (use an ancestor commit or an existing path).")
    return reason, clean_refs


def _check_prose_referrers(root: Path, path: Path, relative: str, drawer_board: Path | None) -> None:
    # Declared fields (a Board's or a task's `pills`) are removed below; a mention in prose is never rewritten.
    excluded = (drawer_board,) if drawer_board is not None else ()
    kept = [item.path for item in referrers_of(root, path, excluded=excluded) if item.referrer.origin != "schema"]
    if kept:
        raise DomainError(
            f"Refusing to retire {relative}: still referenced by {', '.join(dict.fromkeys(kept))}. "
            "Update those first, or pass --force."
        )


def _perform_retirement(root, path, relative, reason, clean_refs, drawer_board, unrouted_drawer) -> RetireResult:
    with doc_access.desk_transaction(root) as transaction:
        unrouted = rewrite_referrers(root, path, None, transaction=transaction)
        record_retirement(root, relative, reason, clean_refs, transaction=transaction)
        if unrouted_drawer:
            if transaction is not None:
                transaction.record(drawer_board)
            drawer_board.write_text(_drawer_bullets_removed(drawer_board, path.stem), encoding="utf-8")
        doc_access.delete_doc(root, path)
    boards = list(dict.fromkeys(location.rsplit(" (", 1)[0] for location in unrouted))
    if unrouted_drawer:
        boards.append(drawer_board.relative_to(root).as_posix())
    return RetireResult(path=relative, reason=reason, refs=clean_refs, boards=tuple(boards))


def _is_retirable_drawer_issue(path: Path, relative: str) -> bool:
    """A drawer issue that is already closed or resolved, or an archived record."""
    if not relative.startswith("desk/drawer/issues/") or path.suffix != ".md" or not path.is_file():
        return False
    from deskops.core.issues import issue_status

    text = path.read_text(encoding="utf-8")
    if issue_status(text) in {"closed", "resolved"}:
        return True
    return _frontmatter_record(text)


def _is_orphan_issue_asset(root: Path, relative: str) -> bool:
    """A file in desk/drawer/issues/assets/<issue>/ whose issue no longer exists."""
    prefix = "desk/drawer/issues/assets/"
    if not relative.startswith(prefix):
        return False
    parts = relative[len(prefix) :].split("/")
    if len(parts) < 2:
        return False
    return not (root / "desk" / "drawer" / "issues" / f"{parts[0]}.md").exists()


def _frontmatter_record(text: str) -> bool:
    return is_record_text(text)


def _drawer_bullets_removed(board: Path, stem: str) -> str | None:
    """The drawer Board without its ``- `<stem>` `` bullets, or None when it has none."""
    text = board.read_text(encoding="utf-8")
    prefix = f"- `{stem}`"
    kept = "".join(line for line in text.splitlines(keepends=True) if not line.startswith(prefix))
    return kept if kept != text else None


RETIREMENTS_LOG = Path("desk") / "retirements.jsonl"


def record_retirement(root: Path, relative: str, reason: str, refs, *, transaction=None) -> Path:
    """Append one JSON line (path, reason, refs) to ``desk/retirements.jsonl``; returns that file.

    The line joins ``transaction`` when given, so a rolled-back retirement leaves no record.
    It is the durable trace of a removal whose --reason/--ref otherwise only reach stdout.
    """
    log_path = Path(root) / RETIREMENTS_LOG
    if transaction is not None:
        transaction.record(RETIREMENTS_LOG.as_posix())
    log_path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"path": relative, "reason": reason, "refs": list(refs)}
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return log_path


def ref_resolves(root: Path, ref: str) -> bool:
    """Whether ``ref`` names an existing path or a commit the closeout gates accept."""
    return _ref_resolves(Path(root), ref, None)


def _ref_resolves(root: Path, ref: str, ref_resolves, git_refs: GitRefChecker | None = None) -> bool:
    if ref_resolves is not None:
        return ref_resolves(ref)
    if (root / ref).exists():
        return True
    from deskops.core.closeout_gates import CloseoutGatesService

    return CloseoutGatesService(root, git_refs=git_refs).reference_points_to_commit(ref)
