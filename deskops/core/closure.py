"""One closure path for task bundles.

Every way of closing a task ends here: ``deskops closeout commit`` (run-linked
and manual routes), ``deskops closeout supersede`` and ``deskops closeout retire``.
The service owns the whole closure, and
``verify_task_closeout`` with it: closeout gates (run whether or not the task is
routed on the Board, W4/N10), Board
update, store untracking, bundle removal, exactly one closing commit carrying
the route's trailers, and the append-only index entry.

``advance`` no longer closes: it refuses at the closeout node and points here.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import tomllib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml
from sldb.api import SLDBStoreError

from deskops.core import closeout_gates as closeout_gates_module
from deskops.core import doc_access, lifecycle
from deskops.core.atoms import reference_points_to_atom
from deskops.core.config import DeskConfig
from deskops.core.constants import SKILL_TREE_PREFIXES
from deskops.core.drawer import DrawerService
from deskops.core.effects import ProcessResult
from deskops.core.identity import load_ecosystem_registry, load_repository_registry
from deskops.core.models import BoardDoc, TaskDoc
from deskops.core.models.task_types import (
    LEGACY_TASK_TYPE_MAP,
    TASK_TYPE_MODELS,
    canonical_task_type_name,
    closeout_evidence_kinds,
    declared_evidence_list,
)
from deskops.core.operations_context import OperationsContext
from deskops.core.references import alert_dangling, dangling_referrers, rewrite_referrers
from deskops.core.util import frontmatter as _frontmatter

if TYPE_CHECKING:
    from deskops.core.closeout_gates import CloseoutGraph, RepositoryReferences


#: Engine of the ``evidence`` receipts ``deskops closeout verify`` writes (CC33a).
EVIDENCE_ENGINE = "deskops-closeout"

#: Environment marker set on a cited-test run launched by ``closeout verify``.
#: A ``closeout verify`` that sees it is already inside such a run (the cited
#: test itself called verify, directly or not), so it must not run the cited
#: tests again: that re-entry is unbounded recursion (each level spawns the
#: next verify) and no per-run timeout can stop it, because every level
#: starts a fresh timeout. The nested verify keeps the existence evidence
#: (inconclusive, as a timeout/collection error already did) and returns.
CITED_TEST_RUN_ENV = "DESKOPS_CLOSEOUT_CITED_TEST_RUN"

#: Seconds a cited test may run under ``closeout verify`` before the run is
#: reported as ``tests_timeout`` instead of hanging verify indefinitely.
CITED_TEST_TIMEOUT_SECONDS = 300

#: ``Closeout-Review`` trailer of a resolved-by close authorized by a human: no review happened.
MANUAL_CLOSE_REVIEW = "none (manual close with a human's explicit permission; no review receipt was recorded)"

#: The terminal lifecycle edge ``closeout commit`` takes, and the code of the finding that
#: blocks closure when that edge does not hold from the task's real node.
COMPLETES_EDGE = "task_completes"
COMPLETES_EDGE_CODE = f"lifecycle/{COMPLETES_EDGE}"

#: The manual terminal edges the alternative closes take, declared as RelationDocs in
#: ``deskops/data/lifecycle/`` from every ritual (``superseded`` sets ``superseded``,
#: ``resolved-by`` sets ``resolved`` and ``legacy-resolved`` sets nothing: the task keeps
#: its status). ``manual`` means plain ``advance`` never takes them; only the closeout
#: route that names the edge does, after checking it here as ``task_completes`` is checked.
SUPERSEDED_EDGE = "superseded"
RESOLVED_BY_EDGE = "resolved-by"
RETIRE_EDGE = "legacy-resolved"


def _leaves_any_edge(root: Path, node: str) -> bool:
    """Whether the desk's graph declares any normal edge leaving ``node`` (``False`` when unreadable)."""
    try:
        return bool(lifecycle.transitions_from(root, node))
    except Exception:  # noqa: BLE001 - an unreadable graph is judged by the packaged edge below
        return False


def _transition_path(by_node: dict[str, list[Any]], source: str, target: str) -> list[str]:
    """The relation types of a shortest path from ``source`` to ``target`` in the desk's
    lifecycle graph (``[]`` when there is none); naming the way to ``task_completes``."""
    seen: dict[str, list[str]] = {source: []}
    frontier = [source]
    while frontier:
        current = frontier.pop(0)
        for transition in by_node.get(current) or []:
            if transition.target in seen:
                continue
            seen[transition.target] = [*seen[current], transition.relation_type]
            if transition.target == target:
                return seen[transition.target]
            frontier.append(transition.target)
    return []


def _normalize_validation_command(value: Any) -> str:
    """A Validation command as written, for comparison: whitespace collapsed, bullet and
    backtick quoting dropped. Two citations of the same command compare equal."""
    text = " ".join(str(value or "").split())
    if text.startswith("- "):
        text = text[2:].lstrip()
    return text.strip("`")


def _validation_commands(task_path: Path, payload: dict[str, Any]) -> list[str]:
    """The commands of the task's ``## Validation`` section, from its model field.

    A task the model rejects is read from its frontmatter, which has no validation field:
    then the section is read from the body, bullet by bullet, skipping the template's
    italic instructions.
    """
    declared = payload.get("validation")
    if declared:
        items = declared if isinstance(declared, (list, tuple)) else [declared]
        return [_normalize_validation_command(item) for item in items if _normalize_validation_command(item)]
    try:
        lines = task_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    commands: list[str] = []
    in_validation = False
    for line in lines:
        if line.startswith("## "):
            if in_validation:
                break
            in_validation = line[3:].strip().lower() == "validation"
            continue
        if not in_validation:
            continue
        text = line.strip()
        if text.startswith("- "):
            text = text[2:].strip()
        if text and not text.startswith("_"):
            commands.append(_normalize_validation_command(text))
    return commands


def _normalize_target_path(value: str) -> str:
    """A repo-relative POSIX path as written: no ``./`` prefix, no trailing slash, no symlink resolution."""
    text = str(value or "").strip()
    while text.startswith("./"):
        text = text[2:]
    return text.rstrip("/")


_TARGET_IDENTITIES: dict[str, tuple[tuple[int, int, int], str]] = {}


def _declared_target_identity(path: Path) -> str:
    """The normalized ``target_identity`` the document at ``path`` declares, or ``""``; parsed
    once per file state (a board checks every task's closeout, and each check asked the same
    materialization documents again: ~700 frontmatter parses per board on deskops' own desk)."""
    try:
        st = path.stat()
    except OSError:
        return ""
    state = (st.st_ino, st.st_mtime_ns, st.st_size)
    hit = _TARGET_IDENTITIES.get(str(path))
    if hit is not None and hit[0] == state:
        return hit[1]
    try:
        payload = _frontmatter(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError):
        payload = None
    target = ""
    if isinstance(payload, dict):
        nested = payload.get("materialization")
        declared = payload.get("target_identity")
        if not declared and isinstance(nested, dict):
            declared = nested.get("target_identity")
        target = _normalize_target_path(declared) if isinstance(declared, str) else ""
    _TARGET_IDENTITIES[str(path)] = (state, target)
    return target


def _missing_target_path(target_id: str) -> str:
    """The path a missing declared target names, without a node-kind prefix such as ``test_file:``.

    The graph may type a declared target by its location (a directory under ``tests/`` is
    reported as ``test_file:tests/...``), so the ``<kind>:`` prefix is dropped before the
    target is compared with the ``target_identity`` the materialization declares.
    """
    text = str(target_id or "").strip()
    kind, sep, rest = text.partition(":")
    if sep and kind and "/" not in kind and kind.replace("_", "").isalnum():
        text = rest
    return _normalize_target_path(text)


def target_covers(target: str, path: str) -> bool:
    """Whether a materialization ``target_identity`` covers the repo-relative ``path``.

    A target covers a file when it is that file or a directory containing it: the
    normalized path equals the target or starts with the target plus ``/``. The
    comparison is lexical and case-sensitive; the directory need not exist.
    """
    normalized_target = _normalize_target_path(target)
    normalized_path = _normalize_target_path(path)
    if not normalized_target or not normalized_path:
        return False
    return normalized_path == normalized_target or normalized_path.startswith(f"{normalized_target}/")


class _NothingStaged(RuntimeError):
    """No path to commit: reported as an exit-1 outcome, with the desk restored."""


class ClosureCommitError(RuntimeError):
    """The closing commit could not be made; the desk was restored."""


@dataclass
class ClosureOutcome:
    """What one closure did, ready for the CLI to print."""

    exit_code: int
    messages: list[str] = field(default_factory=list)


@dataclass(slots=True)
class CloseoutGateReport:
    ok: bool
    evidence: list[str]
    findings: list[dict[str, str]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "evidence": list(self.evidence),
            "findings": [dict(item) for item in self.findings],
        }


class ClosureService:
    """Build the closing commit and its run-index entry as one clean unit.

    ``runs/subagents/index.jsonl`` records ``task_id``, ``run_dir`` and the
    route fields, but not the closing commit hash: the index line is written
    after the commit exists and folded into that same commit with one
    ``git commit --amend --no-edit``, which changes the hash. ``commit`` is
    therefore always null in new entries. Readers resolve the closing commit
    with ``git log -1 --grep 'Task-Id: <task_id>'``, using the trailer every
    closing commit already carries. The amend is limited to the index path so
    the working tree is clean when the command returns.
    """

    REQUIRED_EVIDENCE = ["board.txt", "task.txt", "git-status.txt", "result-summary.md"]

    @classmethod
    def missing_run_evidence(cls, run_dir: Path) -> list[str]:
        """The ``REQUIRED_EVIDENCE`` files absent from ``run_dir``, in declaration order.

        ``closeout commit --run-dir`` refuses on any of them and ``closeout verify --run-dir``
        reports the same ones, so a verify ``ok`` anticipates the commit's evidence check.
        """
        return [name for name in cls.REQUIRED_EVIDENCE if not (Path(run_dir) / name).exists()]

    @staticmethod
    def missing_run_evidence_message(run_dir: Path, missing: list[str]) -> str:
        return f"Missing required evidence in {run_dir}: {', '.join(missing)}"

    def _resolve_run_dir(self, run_dir: str | Path) -> Path:
        resolved = Path(run_dir)
        if not resolved.is_absolute():
            resolved = (self.root / resolved).resolve()
        return resolved

    def __init__(self, root: Path, operations: OperationsContext, runner: Any = None) -> None:
        self._ops = operations
        self._runner = runner if runner is not None else getattr(operations, "process_runner", None)
        self.root = operations.root
        self.desk_root = operations.desk_root
        self._gate_notes: list[str] = []
        self._deferred_cleaned: list[str] = []

    # ---------------------------------------------------------------- routes
    def close_manual(
        self,
        task_id: str,
        *,
        reason: str,
        paths: list[str] | None = None,
        message: str | None = None,
    ) -> ClosureOutcome:
        reason = " ".join((reason or "").split())
        if not reason:
            return ClosureOutcome(
                1,
                ["--no-run needs a non-empty --reason saying why the task closes without a subagent run."],
            )
        subject = message or self._default_subject(task_id)
        trailers = [f"Task-Id: {task_id}", "Closeout-Mode: manual", f"Closeout-Reason: {reason}"]
        return self._close(
            task_id,
            route="manual",
            subject=subject,
            trailers=trailers,
            paths=list(paths or []),
            explicit_paths=paths is not None,
            index_entry={
                "task_id": task_id,
                "run_id": None,
                "run_dir": None,
                "session_sha256": None,
                "mode": "manual",
            },
            success_line=f"Closing commit {{commit}} made manually (no run): {reason}",
            closing_edge=COMPLETES_EDGE,
        )

    def close_superseded(
        self,
        task_id: str,
        *,
        reason: str,
        refs: list[str] | None,
        paths: list[str] | None = None,
        message: str | None = None,
    ) -> ClosureOutcome:
        """Close a task whose subject no longer exists, from any lifecycle node.

        No evidence gates run: tests, atoms and a run would all describe work
        that was never done. The reason and at least one resolvable ref (an
        ancestor commit or an existing path) are the evidence instead, and the
        closing commit says ``Closeout-Mode: superseded``.
        """
        reason = " ".join((reason or "").split())
        if not reason:
            return ClosureOutcome(
                1,
                ["Supersede needs a non-empty --reason saying why the task's subject no longer exists."],
            )

        cleaned_refs = [str(ref).strip() for ref in refs or [] if str(ref).strip()]
        if not cleaned_refs:
            return ClosureOutcome(
                1,
                ["Supersede needs at least one --ref naming an ancestor commit or an existing path."],
            )
        unresolved = [ref for ref in cleaned_refs if not self._ref_resolves(ref)]
        if unresolved:
            return ClosureOutcome(
                1,
                [f"Unresolvable --ref: {', '.join(unresolved)} (need an ancestor commit or an existing path)."],
            )

        task_path = self._task_path(task_id)
        if not task_path.is_file():
            return ClosureOutcome(1, [f"Task not found: {task_id}"])

        original = task_path.read_bytes()
        payload, _ = self._read_closing_task(task_path)
        refusal, warning = self._closing_edge_check(SUPERSEDED_EDGE, payload, str(payload.get("current_node") or ""))
        if refusal:
            return refusal
        trailers = [
            f"Task-Id: {task_id}",
            "Closeout-Mode: superseded",
            f"Closeout-Reason: {reason}",
            *[f"Closeout-Ref: {ref}" for ref in cleaned_refs],
        ]
        try:
            outcome = self._close(
                task_id,
                route="superseded",
                subject=message or self._default_subject(task_id),
                trailers=trailers,
                paths=list(paths or []),
                explicit_paths=True,
                run_gates=False,
                skip_ci_if_desk_only=True,
                index_entry={
                    "task_id": task_id,
                    "run_id": None,
                    "run_dir": None,
                    "session_sha256": None,
                    "mode": "superseded",
                },
                success_line=f"Closing commit {{commit}} made in superseded mode: {reason}",
                closing_edge=SUPERSEDED_EDGE,
            )
        except Exception:
            task_path.write_bytes(original)
            raise
        if outcome.exit_code != 0:
            task_path.write_bytes(original)
        elif warning:
            outcome.messages.append(warning)
        return outcome

    def close_superseded_many(  # noqa: C901  funcion legada compleja
        self,
        task_ids: list[str],
        *,
        reason: str,
        refs: list[str] | None,
        paths: list[str] | None = None,
        message: str | None = None,
    ) -> ClosureOutcome:
        """Close several superseded tasks in ONE commit, one trailer block per task.

        Same evidence as ``close_superseded`` (a shared reason and resolvable refs, no
        gates), shared by every task in the batch. The single commit carries, per task,
        ``Task-Id``/``Closeout-Mode: superseded``/``Closeout-Reason``/``Closeout-Ref``
        trailers (and ``Reviews-Path`` when the task has receipts); every task leaves
        the Board and the store, and the run index gains one entry per task, folded
        into the same commit. A failure restores every task file and the Board.
        """
        unique_ids = list(dict.fromkeys(str(item).strip() for item in task_ids if str(item).strip()))
        if len(unique_ids) <= 1:
            return self.close_superseded(
                unique_ids[0] if unique_ids else "",
                reason=reason,
                refs=refs,
                paths=paths,
                message=message,
            )
        reason = " ".join((reason or "").split())
        if not reason:
            return ClosureOutcome(
                1, ["Supersede needs a non-empty --reason saying why the tasks' subjects no longer exist."]
            )
        cleaned_refs = [str(ref).strip() for ref in refs or [] if str(ref).strip()]
        if not cleaned_refs:
            return ClosureOutcome(
                1, ["Supersede needs at least one --ref naming an ancestor commit or an existing path."]
            )
        unresolved = [ref for ref in cleaned_refs if not self._ref_resolves(ref)]
        if unresolved:
            return ClosureOutcome(
                1, [f"Unresolvable --ref: {', '.join(unresolved)} (need an ancestor commit or an existing path)."]
            )
        task_paths: list[Path] = []
        for task_id in unique_ids:
            task_path = self._task_path(task_id)
            if not task_path.is_file():
                return ClosureOutcome(1, [f"Task not found: {task_id}"])
            if task_path not in task_paths:
                task_paths.append(task_path)
        stems = [path.stem for path in task_paths]
        task_rels = [self._relative(path) for path in task_paths]
        originals = {path: path.read_bytes() for path in task_paths}
        warning: str | None = None
        for path in task_paths:
            payload, _ = self._read_closing_task(path)
            refusal, task_warning = self._closing_edge_check(
                SUPERSEDED_EDGE, payload, str(payload.get("current_node") or "")
            )
            if refusal:
                return refusal
            warning = warning or task_warning
        board_path = self.desk_root / "tasks" / "Board.md"
        sldb_before = self._sldb_snapshot()
        for path in paths or []:
            self._git_text("add", "-A", "--", path, check=False)
        commit_paths: list[str] = list(paths or [])

        def add_commit_path(value: str) -> None:
            if value not in commit_paths:
                commit_paths.append(value)

        dangling_by_rel = {
            self._relative(task_path): dangling_referrers(self.root, task_path, excluded=(board_path,))
            for task_path in task_paths
        }
        paths_to_remove: list[Path] = []
        board_backups: dict[Path, bytes] = {}
        try:
            for task_path, task_rel in zip(task_paths, task_rels, strict=False):
                self._record_uncommitted_task(task_path.stem, task_path, task_rel)
            with doc_access.desk_transaction(self.root):
                # A superseded task leaves the computed board when its file does; purge
                # its route from the Board documents' legacy lists in this same commit.
                board_backups = self._purge_closed_tasks_from_boards(task_paths)
                for board_path in board_backups:
                    board_rel = self._relative(board_path)
                    self._git_text("add", "-A", "--", board_rel, check=False)
                    add_commit_path(board_rel)
                for task_path in task_paths:
                    taken = self._take_closing_edge(task_path, SUPERSEDED_EDGE)
                    if taken is not None and not taken.progressed:
                        raise ClosureCommitError(taken.message)
                stale_reviews = self._untrack_closed_reviews(set(stems))
                for task_path in task_paths:
                    doc_access.untrack_doc(self.root, task_path)
                after = self._sldb_snapshot()
                for sldb_rel, state in after.items():
                    if sldb_before.get(sldb_rel) == state:
                        continue
                    self._git_text("add", "-A", "--", sldb_rel, check=False)
                    add_commit_path(sldb_rel)
                for run_rel in self._unknown_registered_run_docs():
                    self._git_text("add", "--", run_rel, check=False)
                    add_commit_path(run_rel)
                for stem in stems:
                    reviews_rel = self._relative(self.desk_root / "reviews" / stem)
                    if self._git_text("status", "--porcelain", "--", reviews_rel, check=False):
                        self._git_text("add", "-A", "--", reviews_rel, check=False)
                        add_commit_path(reviews_rel)
                self._remove_reviews(stale_reviews, add_commit_path)
                for task_path, task_rel in zip(task_paths, task_rels, strict=False):
                    if self._in_head(task_rel):
                        removed = self._run_git(["git", "rm", "-f", "--", task_rel])
                        if removed.returncode != 0:
                            raise ClosureCommitError(
                                removed.stderr.strip() or removed.stdout.strip() or f"git rm failed for {task_rel}"
                            )
                        add_commit_path(task_rel)
                    else:
                        paths_to_remove.append(task_path)
                trailers: list[str] = []
                for stem in stems:
                    trailers.extend(
                        [
                            f"Task-Id: {stem}",
                            "Closeout-Mode: superseded",
                            f"Closeout-Reason: {reason}",
                            *[f"Closeout-Ref: {ref}" for ref in cleaned_refs],
                        ]
                    )
                    reviews_dir = self.desk_root / "reviews" / stem
                    if reviews_dir.is_dir():
                        trailers.append(f"Reviews-Path: {self._relative(reviews_dir)}")
                subject = message or f"closeout: {'+'.join(stems)}"
                pathspec = [path for path in dict.fromkeys(commit_paths) if self._git_knows(path)]
                if not pathspec:
                    raise ClosureCommitError("None of the paths match a file git knows; nothing to commit.")
                if "[skip ci]" not in subject and all(path.startswith(("desk/", ".sldb/")) for path in pathspec):
                    subject = f"{subject} [skip ci]"
                commit_message = subject + "\n\n" + "\n".join(trailers) + "\n"
                result = self._run_git(["git", "commit", "-m", commit_message, "--", *pathspec])
                if result.returncode != 0:
                    raise ClosureCommitError(result.stderr.strip() or result.stdout.strip())
            for path in paths_to_remove:
                if path.exists():
                    path.unlink()
        except Exception:
            for path in commit_paths + task_rels:
                self._git_text("restore", "--staged", "--", path, check=False)
            for path, saved in originals.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(saved)
            for path, saved in board_backups.items():
                path.write_bytes(saved)
            raise
        for task_rel in task_rels:
            alert_dangling(task_rel, dangling_by_rel.get(task_rel, []))
        index_path = self.root / "runs" / "subagents" / "index.jsonl"
        index_rel = index_path.relative_to(self.root).as_posix()
        index_path.parent.mkdir(parents=True, exist_ok=True)
        index_before = index_path.read_bytes() if index_path.exists() else None
        try:
            with index_path.open("a", encoding="utf-8") as handle:
                for stem in stems:
                    entry = {
                        "task_id": stem,
                        "run_id": None,
                        "run_dir": None,
                        "session_sha256": None,
                        "mode": "superseded",
                        "commit": None,
                    }
                    handle.write(json.dumps(entry) + "\n")
            if not self._git_ignores(index_rel):
                self._git_text("add", "--", index_rel)
                self._git_text("commit", "--amend", "--no-edit", "--", index_rel)
        except Exception:
            if index_before is None:
                index_path.unlink(missing_ok=True)
            else:
                index_path.write_bytes(index_before)
            self._git_text("restore", "--staged", "--", index_rel, check=False)
            raise
        # Read HEAD after the index amend above: amending made a new commit, so a sha read
        # before it would name a commit that is no longer HEAD.
        commit = self._git_text("rev-parse", "HEAD")
        messages = [
            f"Closing commit {commit[:12]} made in superseded mode for {len(stems)} tasks: {reason}",
            f"Index: {index_path}",
        ]
        if warning:
            messages.append(warning)
        return ClosureOutcome(0, messages)

    def defer_task(
        self,
        task_id: str,
        *,
        reason: str,
        refs: list[str] | None = None,
        paths: list[str] | None = None,
        message: str | None = None,
    ) -> ClosureOutcome:
        """Move a task to the drawer as ``deferred`` in one commit, instead of closing it.

        No evidence gates run: a deferred task has no run, tests or commits to show.
        The evidence is a reason and any refs naming an ancestor commit or an existing
        path. The task file moves to ``desk/drawer/tasks/<id>.md`` with status
        ``deferred`` (outside the lifecycle: no ``current_node``, no ``history``), it
        leaves the Board, and every other task whose ``depends_on`` named it (a macro
        citing it) loses that entry in the same commit. The commit carries
        ``Closeout-Mode: deferred`` with ``Closeout-Reason``, one ``Closeout-Ref`` per
        ref and ``[skip ci]`` in the subject.
        """
        reason = " ".join((reason or "").split())
        if not reason:
            return ClosureOutcome(
                1,
                ["Defer needs a non-empty --reason saying why the task is deferred."],
            )
        cleaned_refs = [str(ref).strip() for ref in refs or [] if str(ref).strip()]
        unresolved = [ref for ref in cleaned_refs if not self._ref_resolves(ref)]
        if unresolved:
            return ClosureOutcome(
                1,
                [f"Unresolvable --ref: {', '.join(unresolved)} (need an ancestor commit or an existing path)."],
            )

        task_path = self._task_path(task_id)
        if not task_path.is_file():
            return ClosureOutcome(1, [f"Task not found: {task_id}"])
        drawer = DrawerService(self.root)
        task_id = task_path.stem
        target = drawer.drawer_task_path(task_id)
        if target.exists():
            return ClosureOutcome(1, [f"Drawer task already exists: {self._relative(target)}"])

        # The drawer copy is a new document, so its deferred state never rewrites the
        # lifecycle of the tracked task (which the state machine would refuse): extract
        # the fields, reset the lifecycle fields, and let the model check the result.
        from sldb.api import extract_payload
        from sldb.runtime.validation import render_model_markdown

        try:
            payload = extract_payload(TaskDoc, task_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001 - an unreadable task cannot become a drawer task
            return ClosureOutcome(
                1, [f"Task {task_id} cannot be deferred: its document does not extract as a task ({exc})."]
            )
        payload["id"] = str(payload.get("id") or task_path.stem)
        payload["status"] = "deferred"
        payload["current_node"] = ""
        payload["history"] = []
        payload["from_drawer"] = ""
        try:
            TaskDoc(**payload)
            render_model_markdown(TaskDoc, payload)
        except Exception as exc:  # noqa: BLE001 - refuse before writing anything
            return ClosureOutcome(1, [f"Task {task_id} cannot be deferred as a drawer task: {exc}"])

        target_rel = self._relative(target)
        trailers = [
            f"Task-Id: {task_id}",
            "Closeout-Mode: deferred",
            f"Closeout-Reason: {reason}",
            *[f"Closeout-Ref: {ref}" for ref in cleaned_refs],
            f"Drawer-Path: {target_rel}",
        ]
        subject = message or f"desk(drawer): defer {task_path.stem} [skip ci]"
        original = task_path.read_bytes()
        try:
            outcome = self._close(
                task_id,
                route="deferred",
                subject=subject,
                trailers=trailers,
                paths=list(paths or []),
                explicit_paths=True,
                run_gates=False,
                deferred_to=target,
                deferred_payload=payload,
                index_entry={
                    "task_id": task_id,
                    "run_id": None,
                    "run_dir": None,
                    "session_sha256": None,
                    "mode": "deferred",
                },
                success_line=f"Deferring commit {{commit}} made: {reason}; task deferred to {target_rel}",
            )
        except Exception:
            task_path.write_bytes(original)
            raise
        if outcome.exit_code != 0:
            task_path.write_bytes(original)
        return outcome

    def _resolved_by_declared_evidence(self, payload: dict[str, Any]) -> set[str]:
        """Declared closeout-evidence kinds of a task, for the resolved-by test rule.

        A factory or legacy type name resolves through the evidence table alone,
        without reading the store (reading it can leave derived index files the
        close would otherwise have to account for); only a desk-local type name
        goes through the registered-types registry, as ``_declared_closeout_evidence`` does.
        """
        raw_type = str(payload.get("task_type") or "").strip().lower()
        if raw_type in TASK_TYPE_MODELS or raw_type in LEGACY_TASK_TYPE_MAP:
            kinds = closeout_evidence_kinds(TASK_TYPE_MODELS[canonical_task_type_name(raw_type)]) or ()
            return set(kinds) | set(declared_evidence_list(payload.get("closeout_evidence")))
        type_kinds, evidence_extras, _implicit = self._declared_closeout_evidence(payload)
        return set(type_kinds) | set(evidence_extras)

    def resolved_by_requires_test_or_validation(self, task_id: str) -> bool:
        """Whether ``close_resolved_by`` needs a ``--test``/``--validation`` for this task.

        True when the task type's declared closeout evidence (plus what the task
        adds) includes ``tests`` or ``document``; a type with neither (e.g.
        ``task.aggregate``) closes on the commit ref alone. A task that cannot be
        found counts as requiring one, so the CLI keeps its missing-argument exit.
        """
        task_path = self._task_path(task_id)
        if not task_path.is_file():
            return True
        payload, _ = self._read_closing_task(task_path)
        declared_evidence = self._resolved_by_declared_evidence(payload)
        return "tests" in declared_evidence or "document" in declared_evidence

    def close_resolved_by(  # noqa: C901  funcion legada compleja
        self,
        task_id: str,
        *,
        reason: str,
        refs: list[str] | None,
        tests: list[str] | None,
        paths: list[str] | None = None,
        message: str | None = None,
        validations: list[str] | None = None,
        authorized_by: str | None = None,
    ) -> ClosureOutcome:
        """Close a task whose work already entered the history, for example through a PR.

        The per-file atom gate does not run: the work is already committed. The
        evidence is a reason, at least one ``--ref`` that is HEAD or an ancestor
        commit (further refs may be ancestor commits or http(s) URLs, such as the
        PR) and, only when the task type declares ``tests`` as closeout evidence,
        at least one ``--test`` the tests gate accepts for the task's ``files``
        (a ``task.aggregate``, whose evidence is only the commit, needs none). A
        type that declares ``document`` evidence instead may cite its
        Validation: a ``--validation`` (or a ``--test``) naming a command of the
        task's ``## Validation`` section counts as its test evidence, because a
        document task has no test file of its own to name. Every ref, test and
        validation must resolve; a refusal writes nothing. The task is marked
        ``resolved`` and the closing commit says ``Closeout-Mode: resolved-by``.

        A ref or test may be qualified by a repository of the desk's registry,
        ``<repo-id>:<sha>`` or ``<repo-id>:<test path>``, when the work entered
        another repository: it is checked in that repository's registered root
        (a commit that is its HEAD or an ancestor; a test file of that
        repository's toolchain under one of its test locations or matching its
        desk's declared patterns, which the task's ``files`` do not widen) and
        kept as written in the trailers. A registered root missing on this
        machine refuses the close.

        ``authorized_by`` is the manual close with human permission (JP,
        2026-11-30): the name of the human who explicitly authorized closing the
        integrated task without its review cycle. With it no ``--test`` or
        ``--validation`` is required (any given is still checked), and the closing
        commit says so in the open: ``Closeout-Authorized-By: <name>`` and
        ``Closeout-Review: none ...``; the index entry records ``authorized_by``.
        No review receipt is written. A blank name is refused.
        """
        gates = self._ops.closeout_gates
        reason = " ".join((reason or "").split())
        if not reason:
            return ClosureOutcome(
                1,
                ["Resolved-by needs a non-empty --reason saying where the task's work entered the history."],
            )
        authorizer: str | None = None
        if authorized_by is not None:
            authorizer = " ".join(authorized_by.split())
            if not authorizer:
                return ClosureOutcome(
                    1,
                    [
                        "--authorized-by needs the name of the human who explicitly authorized closing "
                        "this task without its review cycle."
                    ],
                )

        cleaned_refs = [str(ref).strip() for ref in refs or [] if str(ref).strip()]
        cleaned_tests = [str(test).strip() for test in tests or [] if str(test).strip()]
        cleaned_validations = [str(v).strip() for v in validations or [] if str(v).strip()]
        try:
            qualified = self._repository_references([*cleaned_refs, *cleaned_tests])
        except SLDBStoreError as exc:
            return ClosureOutcome(1, [f"Could not read the repository registry: {exc}"])
        if refusal := self._missing_registered_root(qualified, cleaned_refs, ecosystem=True):
            return refusal

        def ref_is_commit(ref: str) -> bool:
            return qualified.points_to_commit(ref, gates)

        def ref_is_url(ref: str) -> bool:
            return qualified.split(ref, ecosystem=True)[0] is None and gates.reference_points_to_url(ref)

        unresolved_refs = [ref for ref in cleaned_refs if not ref_is_commit(ref) and not ref_is_url(ref)]
        if unresolved_refs:
            return ClosureOutcome(
                1,
                [
                    f"Unresolvable --ref: {', '.join(unresolved_refs)} "
                    "(need a commit that is HEAD or an ancestor, or an http(s) URL)."
                ],
            )
        if not any(ref_is_commit(ref) for ref in cleaned_refs):
            return ClosureOutcome(
                1,
                ["Resolved-by needs at least one --ref naming a commit that is HEAD or an ancestor."],
            )

        task_path = self._task_path(task_id)
        if not task_path.is_file():
            return ClosureOutcome(1, [f"Task not found: {task_id}"])

        original = task_path.read_bytes()
        # A task the model rejects is read from its frontmatter, as supersede does: the gates
        # below use its declared files all the same.
        payload, _ = self._read_closing_task(task_path)
        task_files = list(payload.get("files") or [])
        # --test is required only when the type (plus what the task adds) declares
        # tests evidence; a type with neither tests nor document evidence (e.g.
        # task.aggregate, [commit]) closes on the ref alone.
        declared_evidence = self._resolved_by_declared_evidence(payload)
        tests_declared = "tests" in declared_evidence
        # A type with document evidence instead of tests (task.docs/task.decision,
        # [commit, document]) has no test file of its own to name: citing one of its
        # Validation commands is its test evidence.
        validation_types = "document" in declared_evidence
        declared_validations = {_normalize_validation_command(cmd) for cmd in _validation_commands(task_path, payload)}
        if refusal := self._missing_registered_root(qualified, cleaned_tests):
            return refusal

        def test_is_accepted(test: str) -> bool:
            entry, value = qualified.split(test)
            if entry is not None:
                # The task's files widen where tests live in this repository only.
                return qualified.gates(entry).reference_points_to_test(value)
            return gates.reference_points_to_test(value, files=task_files)

        accepted_tests: list[str] = []
        validation_tests: list[str] = []
        unresolved_tests: list[str] = []
        for test in cleaned_tests:
            if test_is_accepted(test):
                accepted_tests.append(test)
            elif validation_types and _normalize_validation_command(test) in declared_validations:
                validation_tests.append(test)
            else:
                unresolved_tests.append(test)
        if unresolved_tests:
            return ClosureOutcome(
                1,
                [
                    f"Unresolvable --test: {', '.join(unresolved_tests)} "
                    "(need an existing test file the tests gate accepts: under a tests/ directory, "
                    "a Clojure *_test.clj[cs] under test/, a path matching the desk's declared "
                    "closeout_test_patterns, or declared in the task's files)"
                    + ("." if not validation_types else ", or a command from the task's Validation section.")
                ],
            )
        unresolved_validations = [
            v for v in cleaned_validations if _normalize_validation_command(v) not in declared_validations
        ]
        if unresolved_validations:
            return ClosureOutcome(
                1,
                [
                    f"Unresolvable --validation: {', '.join(unresolved_validations)} "
                    "(need a command from the task's Validation section)."
                ],
            )
        if authorizer is not None:
            pass
        elif tests_declared:
            if not accepted_tests:
                return ClosureOutcome(
                    1,
                    ["Resolved-by needs at least one --test naming a test file the tests gate accepts."],
                )
        elif validation_types and not accepted_tests and not validation_tests and not cleaned_validations:
            return ClosureOutcome(
                1,
                [
                    "Resolved-by needs at least one --test naming a test file the tests gate "
                    "accepts, or a --validation citing a command from the task's Validation section."
                ],
            )

        refusal, warning = self._closing_edge_check(RESOLVED_BY_EDGE, payload, str(payload.get("current_node") or ""))
        if refusal:
            return refusal
        trailers = [
            f"Task-Id: {task_id}",
            "Closeout-Mode: resolved-by",
            f"Closeout-Reason: {reason}",
            *[f"Closeout-Ref: {ref}" for ref in cleaned_refs],
            *[f"Closeout-Test: {test}" for test in accepted_tests],
            *[f"Closeout-Validation: {v}" for v in [*validation_tests, *cleaned_validations]],
        ]
        index_entry: dict[str, Any] = {
            "task_id": task_id,
            "run_id": None,
            "run_dir": None,
            "session_sha256": None,
            "mode": "resolved-by",
        }
        success_line = f"Closing commit {{commit}} made in resolved-by mode: {reason}"
        if authorizer is not None:
            trailers += [f"Closeout-Authorized-By: {authorizer}", f"Closeout-Review: {MANUAL_CLOSE_REVIEW}"]
            index_entry["authorized_by"] = authorizer
            success_line = (
                f"Closing commit {{commit}} made in resolved-by mode, manually, authorized by "
                f"{authorizer} (no review receipt): {reason}"
            )
        try:
            outcome = self._close(
                task_id,
                route="resolved-by",
                subject=message or self._default_subject(task_id),
                trailers=trailers,
                paths=list(paths or []),
                explicit_paths=True,
                run_gates=False,
                index_entry=index_entry,
                success_line=success_line,
                closing_edge=RESOLVED_BY_EDGE,
            )
        except Exception:
            task_path.write_bytes(original)
            raise
        if outcome.exit_code != 0:
            task_path.write_bytes(original)
        elif warning:
            outcome.messages.append(warning)
        return outcome

    def _repository_references(self, references: list[str]) -> RepositoryReferences:
        """The splitter of ``<repo-id>:<value>`` references over the desk's own registry.

        The registry (``desk/registry/repo-*.md``) is read only when a reference has a
        ``:`` and is not a URL, so a close with plain references never depends on it. Commit
        references (``ecosystem=True``) fall back to the ecosystem registry, read only when a
        prefix is missing from the desk's registry.
        """
        entries: list[Any] = []
        own_identity: str | None = None
        if any(":" in ref and not closeout_gates_module.URL_PATTERN.fullmatch(ref) for ref in references):
            entries = load_repository_registry(self.desk_root, self.root)
            own_identity = DeskConfig.load(self.desk_root).project_identity
        return closeout_gates_module.RepositoryReferences(
            self.root,
            entries,
            own_identity=own_identity,
            ecosystem=load_ecosystem_registry,
            git_refs=getattr(self._ops, "git_ref_checker", None),
        )

    def _verify_repository_references(self, references: list[str]) -> RepositoryReferences:
        """``_repository_references`` for verify: a registry it cannot read resolves nothing, never raises."""
        try:
            return self._repository_references(references)
        except SLDBStoreError:
            return closeout_gates_module.RepositoryReferences(
                self.root, [], ecosystem=load_ecosystem_registry, git_refs=getattr(self._ops, "git_ref_checker", None)
            )

    @staticmethod
    def _missing_registered_root(
        qualified: RepositoryReferences, references: list[str], *, ecosystem: bool = False
    ) -> ClosureOutcome | None:
        for ref in references:
            entry, _value = qualified.split(ref, ecosystem=ecosystem)
            if entry is not None and (message := qualified.missing_root_message(entry)):
                return ClosureOutcome(1, [message])
        return None

    def close_retired(
        self,
        task_id: str,
        *,
        reason: str,
        refs: list[str] | None,
        paths: list[str] | None = None,
        message: str | None = None,
    ) -> ClosureOutcome:
        """Remove a task that was already resolved before the ritual lifecycle.

        The task keeps its status: it is not made ``superseded`` and no evidence
        gates run. Which statuses may retire is the declared condition of the ``legacy-resolved``
        edge, judged by ``_closing_edge_check`` like every closing edge; this route adds no
        status check of its own. A reason and at least one ref that is HEAD or an ancestor
        commit are the evidence instead, and the closing commit says
        ``Closeout-Mode: legacy-resolved``.
        """
        reason = " ".join((reason or "").split())
        if not reason:
            return ClosureOutcome(
                1,
                ["Retire needs a non-empty --reason saying why the task is already resolved."],
            )

        cleaned_refs = [str(ref).strip() for ref in refs or [] if str(ref).strip()]
        if not cleaned_refs:
            return ClosureOutcome(
                1,
                ["Retire needs at least one --ref naming a commit that is HEAD or an ancestor."],
            )
        unresolved = [ref for ref in cleaned_refs if not self._ops.closeout_gates.reference_points_to_commit(ref)]
        if unresolved:
            return ClosureOutcome(
                1,
                [f"Unresolvable --ref: {', '.join(unresolved)} (need a commit that is HEAD or an ancestor)."],
            )

        task_path = self._task_path(task_id)
        if not task_path.is_file():
            return ClosureOutcome(1, [f"Task not found: {task_id}"])

        # Read from the frontmatter, not the model: the model rejects exactly the pre-CC31
        # tasks retire is for (a terminal or drawer status with an empty history at a node).
        payload = _frontmatter(task_path.read_text(encoding="utf-8"))
        status = str(payload.get("status") or "").strip().lower()
        refusal, warning = self._closing_edge_check(
            RETIRE_EDGE,
            {**payload, "status": status},
            str(payload.get("current_node") or ""),
        )
        if refusal:
            return refusal
        trailers = [
            f"Task-Id: {task_id}",
            "Closeout-Mode: legacy-resolved",
            f"Closeout-Reason: {reason}",
            *[f"Closeout-Ref: {ref}" for ref in cleaned_refs],
        ]
        outcome = self._close(
            task_id,
            route="legacy-resolved",
            subject=message or self._default_subject(task_id),
            trailers=trailers,
            paths=list(paths or []),
            explicit_paths=True,
            run_gates=False,
            skip_ci_if_desk_only=True,
            index_entry={
                "task_id": task_id,
                "run_id": None,
                "run_dir": None,
                "session_sha256": None,
                "mode": "legacy-resolved",
            },
            success_line=f"Closing commit {{commit}} made in legacy-resolved mode: {reason}",
            closing_edge=RETIRE_EDGE,
        )
        if warning and outcome.exit_code == 0:
            outcome.messages.append(warning)
        return outcome

    @staticmethod
    def _read_closing_task(task_path: Path) -> tuple[dict[str, Any], bool]:
        """The task's fields and whether the model reads it.

        A task whose lifecycle the model rejects (a legacy state no table decides) is read from
        its frontmatter instead, so supersede and resolved-by can still close it.
        """
        try:
            return doc_access.read_doc(task_path, TaskDoc), True
        except Exception:  # noqa: BLE001 - the model rejects the task: read it from its frontmatter
            return _frontmatter(task_path.read_text(encoding="utf-8")), False

    def _ref_resolves(self, reference: str) -> bool:
        if self._ops.closeout_gates.reference_points_to_commit(reference):
            return True
        path = Path(reference)
        if not path.is_absolute():
            path = self.root / path
        return path.exists()

    def close_with_run(
        self,
        task_id: str,
        *,
        run_dir: str | Path,
        paths: list[str] | None = None,
        run_id: str | None = None,
        session: str | None = None,
        message: str | None = None,
    ) -> ClosureOutcome:
        root = self.root
        resolved_run_dir = self._resolve_run_dir(run_dir)

        if not self._is_under(resolved_run_dir, root / "runs" / "subagents"):
            return ClosureOutcome(1, [f"Run dir must live under runs/subagents/: {resolved_run_dir}"])
        if not resolved_run_dir.is_dir():
            return ClosureOutcome(1, [f"Run dir not found: {resolved_run_dir}"])

        missing = self.missing_run_evidence(resolved_run_dir)
        if missing:
            return ClosureOutcome(1, [self.missing_run_evidence_message(resolved_run_dir, missing)])

        manifest_path = resolved_run_dir / "run.yaml"
        manifest: dict[str, Any] = {}
        # Legítimo: run.yaml es archivo de trabajo del run, no documento de un store.
        if manifest_path.exists():
            manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}

        run_id = run_id or manifest.get("run_id")
        session = session or manifest.get("session")
        session_sha256 = manifest.get("session_sha256")
        session_path = Path(str(session)) if session else None
        if session_path and session_path.is_file():
            session_sha256 = hashlib.sha256(session_path.read_bytes()).hexdigest()

        rel_run_dir = resolved_run_dir.relative_to(root).as_posix()
        manifest.update(
            {
                "task_id": task_id,
                "run_dir": rel_run_dir,
                "run_id": run_id,
                "session": session,
                "session_sha256": session_sha256,
            }
        )
        manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=True), encoding="utf-8")

        staged_paths = list(paths) if paths is not None else list(manifest.get("touched") or [])
        trailers = [f"Task-Id: {task_id}", f"Run-Dir: {rel_run_dir}"]
        if run_id:
            trailers.append(f"Run-Id: {run_id}")
        if session_sha256:
            trailers.append(f"Session-Sha256: {session_sha256}")

        previous = self._update_run_doc(rel_run_dir)
        try:
            outcome = self._close(
                task_id,
                route="run",
                subject=message or self._default_subject(task_id),
                trailers=trailers,
                paths=staged_paths,
                explicit_paths=True,
                extra_stage_paths=[rel_run_dir],
                index_entry={
                    "task_id": task_id,
                    "run_id": run_id,
                    "run_dir": rel_run_dir,
                    "session_sha256": session_sha256,
                },
                success_line=f"Closing commit {{commit}} linked to run {rel_run_dir}",
                closing_edge=COMPLETES_EDGE,
            )
        except Exception:
            self._restore_run_doc(rel_run_dir, previous)
            raise
        if outcome.exit_code != 0:
            self._restore_run_doc(rel_run_dir, previous)
        else:
            # The hash cannot ride inside the commit it names: it lands in the working tree.
            self._finish_run_doc(rel_run_dir, self._git_text("rev-parse", "HEAD"))
        return outcome

    def _restore_run_doc(self, rel_run_dir: str, previous: dict[str, Any] | None) -> None:
        if previous is None:
            return
        from deskops.core.models import RunDoc

        try:
            doc_access.write_doc(self.root, self.root / rel_run_dir / "run.md", RunDoc, previous)
        except Exception:  # noqa: BLE001
            return

    def _update_run_doc(self, rel_run_dir: str) -> dict[str, Any] | None:
        """Mark the RunDoc whose run_dir is ``rel_run_dir`` as finished (outcome, ended_at).

        Only a run-dir close reaches this; resolved-by has no run dir. commit_sha
        is filled once the commit exists (see ``_finish_run_doc``).
        """
        from deskops.core.models import RunDoc

        path = self.root / rel_run_dir / "run.md"
        if not path.is_file():
            return None
        try:
            payload = doc_access.read_doc(path, RunDoc)
            if payload.get("run_dir") != rel_run_dir:
                return None
            previous = dict(payload)
            payload["outcome"] = "success"
            payload["ended_at"] = datetime.now(UTC).replace(microsecond=0).isoformat()
            doc_access.write_doc(self.root, path, RunDoc, payload)
            return previous
        except Exception:  # noqa: BLE001 - a malformed RunDoc must not block the close
            return None

    def _finish_run_doc(self, rel_run_dir: str, commit: str) -> None:
        from deskops.core.models import RunDoc

        path = self.root / rel_run_dir / "run.md"
        if not path.is_file():
            return
        try:
            payload = doc_access.read_doc(path, RunDoc)
            if payload.get("run_dir") != rel_run_dir:
                return
            payload["commit_sha"] = commit
            doc_access.write_doc(self.root, path, RunDoc, payload)
        except Exception:  # noqa: BLE001
            return

    # ---------------------------------------------------------------- internals
    def _close(  # noqa: C901  funcion legada compleja
        self,
        task_id: str,
        *,
        route: str,
        subject: str,
        trailers: list[str],
        paths: list[str],
        explicit_paths: bool,
        index_entry: dict[str, Any],
        success_line: str,
        task_path: Path | None = None,
        extra_stage_paths: list[str] | None = None,
        run_gates: bool = True,
        deferred_to: Path | None = None,
        deferred_payload: dict[str, Any] | None = None,
        skip_ci_if_desk_only: bool = False,
        closing_edge: str | None = None,
    ) -> ClosureOutcome:
        self._gate_notes = []
        self._deferred_cleaned = []
        sldb_before = self._sldb_snapshot()
        task_path = task_path or self._task_path(task_id)
        task_rel = self._relative(task_path)
        board_path = self.desk_root / "tasks" / "Board.md"
        routed = self._board_routes(board_path, task_id, task_path)

        # W4/N10: the gate is not board-routing's to skip -- it runs for every tracked
        # task (and, as before, for a routed one, whose untracked state the gate names).
        # Only a task no store tracks and no board routes keeps the pre-gate path.
        if run_gates and task_path.exists() and (routed or self._ops.task_document(task_path) is not None):
            gate_outcome = self._gate_outcome(task_id)
            if gate_outcome is not None:
                return gate_outcome

        if explicit_paths:
            for path in paths:
                self._git_text("add", "-A", "--", path, check=False)
            for path in extra_stage_paths or []:
                self._git_text("add", "-A", "--", path, check=False)

        commit_paths: list[str] = []
        if explicit_paths:
            commit_paths.extend(paths)
            commit_paths.extend(extra_stage_paths or [])

        def add_commit_path(path: str) -> None:
            if path not in commit_paths:
                commit_paths.append(path)

        task_bytes = task_path.read_bytes() if task_path.exists() else None
        # Read before the close deletes the task: the commits it cites as commit evidence.
        cited_refs, cited_receipts = (
            self._cited_commit_evidence(task_id, task_path) if task_bytes is not None else ([], set())
        )
        paths_to_remove: list[Path] = []
        board_backups: dict[Path, bytes] = {}
        # The close deletes the task, which unroutes it from the computed Board; what else
        # names it is left as it is and reported. The Board's own legacy `tasks` list is
        # the exception: the closed task's route leaves it in this same commit, below.
        dangling = (
            dangling_referrers(self.root, task_path, excluded=(board_path,) if routed else ())
            if task_bytes is not None
            else []
        )
        # A deferral also takes the task out of every other task's depends_on (the macros
        # citing it): snapshot those files now, so a failure restores them byte for byte.
        defer_candidates: list[Path] = (
            self._depends_on_referrers(task_id, task_path) if deferred_to is not None and task_bytes is not None else []
        )
        defer_backups = {path: path.read_bytes() for path in defer_candidates}

        try:
            if task_bytes is not None:
                # A task created and closed between two commits never reached HEAD.
                # Record its body first so the closing commit does not erase it.
                self._record_uncommitted_task(task_id, task_path, task_rel)

            with doc_access.desk_transaction(self.root) as tx:
                # The deleted task file unroutes it from the computed board; purge its
                # route from the Board documents' legacy lists too, in this transaction
                # and this commit, so no dead route survives the close.
                if task_bytes is not None:
                    board_backups = self._purge_closed_tasks_from_boards([task_path])
                    for board_path in board_backups:
                        board_rel = self._relative(board_path)
                        self._git_text("add", "-A", "--", board_rel, check=False)
                        add_commit_path(board_rel)

                if deferred_to is not None and task_bytes is not None:
                    # Before untracking: drop the depends_on field references to the moved
                    # task. rewrite_referrers joins this transaction (and finds nothing on a
                    # store-less desk), so any candidate it did not clean is edited by hand.
                    cleaned = rewrite_referrers(
                        self.root, task_path, None, transaction=tx, excluded=(board_path,) if routed else ()
                    )
                    cleaned_paths = {location.split(" (", 1)[0] for location in cleaned}
                    for location in cleaned:
                        rel = location.split(" (", 1)[0]
                        self._git_text("add", "-A", "--", rel, check=False)
                        add_commit_path(rel)
                    for candidate in defer_candidates:
                        rel = self._relative(candidate)
                        if rel in cleaned_paths:
                            continue
                        text = candidate.read_text(encoding="utf-8")
                        updated = self._without_depends_on(text, task_id)
                        if updated == text:
                            continue
                        if tx is not None:
                            tx.record(rel)
                        candidate.write_text(updated, encoding="utf-8")
                        cleaned.append(f"{rel} (depends_on)")
                        cleaned_paths.add(rel)
                        self._git_text("add", "-A", "--", rel, check=False)
                        add_commit_path(rel)
                    self._deferred_cleaned = cleaned

                # The closing edge is taken with sldb's primitive inside this same
                # transaction: the state move it writes is the one the closing commit
                # deletes, and a refusal or failure rolls the whole close back.
                if closing_edge is not None and task_bytes is not None:
                    taken = self._take_closing_edge(task_path, closing_edge)
                    if taken is not None and not taken.progressed:
                        raise ClosureCommitError(taken.message)
                stale_reviews = self._untrack_closed_reviews({task_id})
                if task_bytes is not None:
                    doc_access.untrack_doc(self.root, task_path)

                if deferred_to is not None and deferred_payload is not None and task_bytes is not None:
                    deferred_to.parent.mkdir(parents=True, exist_ok=True)
                    doc_access.create_doc(
                        self.root,
                        deferred_to,
                        TaskDoc,
                        deferred_payload,
                        DrawerService.drawer_task_name(task_id),
                    )
                    drawer_rel = self._relative(deferred_to)
                    self._git_text("add", "-A", "--", drawer_rel, check=False)
                    add_commit_path(drawer_rel)

                # Only what this close wrote: never a .sldb file that was already untracked
                # (or already modified and left alone) before it started.
                after = self._sldb_snapshot()
                for sldb_rel, state in after.items():
                    if sldb_before.get(sldb_rel) == state:
                        continue
                    self._git_text("add", "-A", "--", sldb_rel, check=False)
                    add_commit_path(sldb_rel)

                # The store this commit publishes may register RunDocs of other runs whose
                # run.md git has never seen; a clean clone could not build that store.
                for run_rel in self._unknown_registered_run_docs():
                    self._git_text("add", "--", run_rel, check=False)
                    add_commit_path(run_rel)

                # The desk/reviews/<task> projection of the evidence receipts verify wrote
                # (`.sldb/core` is ignored: the .md files are the truth) enters the same closing commit.
                reviews_rel = self._relative(self.desk_root / "reviews" / task_id)
                if self._git_text("status", "--porcelain", "--", reviews_rel, check=False):
                    self._git_text("add", "-A", "--", reviews_rel, check=False)
                    add_commit_path(reviews_rel)
                self._remove_reviews(stale_reviews, add_commit_path)

                if task_bytes is not None:
                    # Committed means present in HEAD, not merely staged: a directory in
                    # --paths can stage a task created in this cycle, and HEAD never had it.
                    in_head = self._in_head(task_rel)
                    if not in_head:
                        self._git_text("rm", "--cached", "-q", "--ignore-unmatch", "--", task_rel, check=False)
                    if in_head:
                        removed = self._run_git(["git", "rm", "-f", "--", task_rel])
                        if removed.returncode != 0:
                            raise ClosureCommitError(
                                removed.stderr.strip() or removed.stdout.strip() or f"git rm failed for {task_rel}"
                            )
                        add_commit_path(task_rel)
                    else:
                        paths_to_remove.append(task_path)

                if not explicit_paths and not (
                    commit_paths and self._git_text("diff", "--cached", "--name-only", "--", *commit_paths, check=False)
                ):
                    modified = self._git_text("status", "--porcelain", "--untracked-files=all", check=False)
                    hint = "Pass --paths" if route == "manual" else "Pass --paths or record 'touched' in run.yaml"
                    raise _NothingStaged(
                        f"Nothing staged and no paths given. {hint}."
                        + (
                            f"\nModified paths (git status --porcelain):\n{modified}"
                            if modified
                            else "\nNo modified paths."
                        )
                    )

                # Name the evidence receipts this close carries (desk/reviews/<task>),
                # so they are not left orphaned without a pointer from the commit.
                reviews_dir = self.desk_root / "reviews" / task_id
                if reviews_dir.is_dir():
                    trailer = f"Reviews-Path: {self._relative(reviews_dir)}"
                    if trailer not in trailers:
                        trailers = [*trailers, trailer]
                message = subject + "\n\n" + "\n".join(trailers) + "\n"

                head_task_id = self._git_text("log", "-1", "--format=%(trailers:key=Task-Id,valueonly)", check=False)
                head_mode = self._git_text("log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)", check=False)
                # Without --paths the commit is still limited to what the close itself staged:
                # a change somebody else already staged must not ride along.
                pathspec = list(dict.fromkeys(commit_paths))
                if pathspec:
                    # A path git knows neither in the index nor in HEAD (a directory whose
                    # only file was the never-committed task) would fail the whole commit.
                    pathspec = [path for path in pathspec if self._git_knows(path)]
                    if not pathspec:
                        raise ClosureCommitError("None of the --paths match a file git knows; nothing to commit.")
                # A closing commit that only touches desk/ and .sldb/ carries [skip ci]
                # when its route asks for it (supersede/retire: no code changed).
                if (
                    skip_ci_if_desk_only
                    and "[skip ci]" not in subject
                    and pathspec
                    and all(path.startswith(("desk/", ".sldb/")) for path in pathspec)
                ):
                    subject = f"{subject} [skip ci]"
                    message = subject + "\n\n" + "\n".join(trailers) + "\n"
                if (
                    head_task_id == task_id
                    and head_mode != "record"
                    and not self._head_is_cited(cited_refs, cited_receipts)
                ):
                    argv = ["commit", "--amend", "--no-edit"]
                else:
                    argv = ["commit", "-m", message]
                if pathspec:
                    argv.extend(["--", *pathspec])

                result = self._run_git(["git", *argv])
                if result.returncode != 0:
                    raise ClosureCommitError(result.stderr.strip() or result.stdout.strip())

            # The commit exists; only now remove an untracked bundle from disk.
            for path in paths_to_remove:
                if path.exists():
                    path.unlink()
        except Exception:
            self._restore_index(commit_paths, task_rel)
            if task_bytes is not None:
                task_path.parent.mkdir(parents=True, exist_ok=True)
                task_path.write_bytes(task_bytes)
            for board_path, saved in board_backups.items():
                board_path.write_bytes(saved)
            if deferred_to is not None:
                if deferred_to.exists():
                    deferred_to.unlink()
                for candidate, saved in defer_backups.items():
                    candidate.write_bytes(saved)
            if isinstance(sys.exc_info()[1], _NothingStaged):
                return ClosureOutcome(1, [str(sys.exc_info()[1])])
            raise

        if deferred_to is not None:
            # The depends_on references this deferral removed are not dangling any more.
            cleaned_paths = {location.split(" (", 1)[0] for location in self._deferred_cleaned}
            dangling = [
                item for item in dangling if not (item.referrer.field == "depends_on" and item.path in cleaned_paths)
            ]
        alert_dangling(task_rel, dangling)
        commit = self._git_text("rev-parse", "HEAD")
        messages: list[str] = []
        if index_entry:
            index_path = self.root / "runs" / "subagents" / "index.jsonl"
            index_rel = index_path.relative_to(self.root).as_posix()
            index_path.parent.mkdir(parents=True, exist_ok=True)
            index_before = index_path.read_bytes() if index_path.exists() else None
            entry = {**index_entry, "commit": None}
            with index_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry) + "\n")
            try:
                # A project that ignores the run index keeps it local: the entry is written,
                # but neither staged nor folded into the closing commit (the trailer is enough).
                if not self._git_ignores(index_rel):
                    self._git_text("add", "--", index_rel)
                    self._git_text("commit", "--amend", "--no-edit", "--", index_rel)
            except Exception:
                if index_before is None:
                    index_path.unlink(missing_ok=True)
                else:
                    index_path.write_bytes(index_before)
                self._git_text("restore", "--staged", "--", index_rel, check=False)
                raise
            commit = self._git_text("rev-parse", "HEAD")
            messages.append(f"Index: {index_path}")
        messages = [*self._gate_notes, *messages] if run_gates else messages
        if success_line:
            # Not str.format: the line already carries the operator's --reason, whose braces
            # are text. Only its leading {commit} placeholder is filled.
            messages.insert(0, success_line.replace("{commit}", commit[:12], 1))
        return ClosureOutcome(0, messages)

    def _gate_outcome(self, task_id: str) -> ClosureOutcome | None:
        """Evaluate the task type's closeout rule (``rule-closeout-<type>``, CC33b) on the
        evidence receipts ``deskops closeout verify`` wrote; this path writes none (b2).

        The rule runs as it does on the ``task_completes`` edge: ``on_transition`` with the task
        read at its real ``current_node``. An error finding blocks the commit and is printed with the
        rule, clause and values seen; verify runs read-only first so its declared/found line and
        alerts are always reported.
        """
        self._gate_notes = []
        blocked = f"Closeout gate blocked {task_id}; the closing commit was not made."
        try:
            report = self.verify_task_closeout(task_id, execute_tests=True)
        except Exception as exc:  # noqa: BLE001 - a gate that cannot run blocks closure
            return ClosureOutcome(1, [blocked, f"- {exc}"])
        notes = [f"Closeout gate: {report.get('summary', '')}"]
        for alert in report.get("alerts") or []:
            notes.append(f"ALERTA {alert.get('code', 'alert')}: {alert.get('message', '')}")
        self._gate_notes = notes
        try:
            findings = self.closeout_rule_findings(task_id)
        except Exception as exc:  # noqa: BLE001 - a rule that cannot run blocks closure
            return ClosureOutcome(1, [blocked, *notes, f"- {exc}"])
        errors = [finding for finding in findings if finding.get("level") == "error"]
        # A cited Python test that fails now blocks even under an accepted receipt
        # written when it passed (N3): the receipt anchors the task, not the test file.
        tests_gate = (report.get("gates") or {}).get("tests") or {}
        failed_tests = [
            str(f.get("message") or f.get("code"))
            for f in tests_gate.get("findings") or []
            if f.get("code") == "tests_failed"
        ]
        if failed_tests:
            return ClosureOutcome(1, [blocked, *notes, *(f"- {message}" for message in failed_tests)])
        if not errors:
            return None
        lines = [blocked, *notes, *(f"- {lifecycle.finding_line(finding)}" for finding in errors)]
        if not all(finding.get("code") == COMPLETES_EDGE_CODE for finding in errors):
            lines.append(
                f"Run 'deskops closeout verify --task {task_id}' to write the evidence receipts the rule asks for, "
                "then commit again."
            )
        return ClosureOutcome(1, lines)

    def closeout_rule_findings(self, task_id: str) -> list[dict[str, Any]]:
        """The findings of the task's ``on_transition`` rules read at its real ``current_node``:
        its type's closeout rule and any rule the desk adds there. The whole ``task_completes``
        edge is evaluated from that node (source and condition): a task that is not at the
        edge's source, or whose payload does not hold its condition, is blocked with a
        ``lifecycle/task_completes`` error finding instead of being read as if it were there.
        A task the store does not track cannot be evaluated and raises."""
        task_path = self._task_path(task_id)
        document = self._ops.task_document(task_path)
        if document is None:
            raise RuntimeError(
                f"{self._relative(task_path)} is not tracked in the desk's store, so its closeout rule cannot run; "
                "track it with 'deskops desk update --apply'."
            )
        payload = dict(doc_access.resolve_task_payload(self.root, task_path.stem))
        # An empty current_node is the entry node (what ``advance`` reads it as); never closeout.
        node = str(payload.get("current_node") or lifecycle.entry_node())
        payload["current_node"] = node
        edge = next(
            (t for t in lifecycle.transitions_from(self.root, node) if t.relation_type == COMPLETES_EDGE),
            None,
        )
        if edge is None:
            return [self._completes_edge_finding(document, task_id, node, payload)]
        if edge.condition and not lifecycle.condition_holds(edge.condition, payload):
            return [
                {
                    "level": "error",
                    "code": COMPLETES_EDGE_CODE,
                    "subject": document,
                    "what": f"{COMPLETES_EDGE} condition '{edge.condition}' does not hold at '{node}' "
                    f"(status: '{payload.get('status') or ''}'); the task does not close from here.",
                }
            ]
        return lifecycle.transition_findings(self.root, document, payload)

    def _closing_edge_subject(self, task_path: Path, relation_type: str) -> tuple[str, str, str] | None:
        """``(document, node, status)`` to take ``relation_type`` on this task, or ``None`` when the
        close keeps today's path without taking the edge: no store, the task untracked in it, a
        payload the model rejects (the legacy tasks ``retire`` and the frontmatter-read closes
        exist for), or a desk graph that does not declare the edge from the task's node (the
        ``_closing_edge_check`` warning case). When it returns a subject, ``_take_closing_edge``
        still decides by dry take whether the primitive can take it here.
        """
        if not doc_access.has_store(self.root) or not task_path.is_file():
            return None
        document = lifecycle.task_document(self.root, task_path)
        if document is None:
            return None
        try:
            payload = doc_access.read_doc(task_path, TaskDoc)
        except Exception:  # noqa: BLE001 - a task the model rejects closes as before, untaken
            return None
        node = str(payload.get("current_node") or lifecycle.entry_node())
        try:
            declared = [
                t.relation_type
                for t in [
                    *lifecycle.transitions_from(self.root, node),
                    *lifecycle.transitions_from(self.root, node, manual=True),
                ]
            ]
        except Exception:  # noqa: BLE001 - an unreadable graph is judged by the packaged edge
            return None
        if relation_type not in declared:
            return None
        return document, node, str(payload.get("status") or "")

    def _take_closing_edge(self, task_path: Path, relation_type: str) -> lifecycle.TransitionResult | None:
        """Take the closing edge on the task with sldb's primitive (``lifecycle.take``), or ``None``
        when the close keeps today's untaken path.

        A dry take decides: when the primitive cannot take the edge -- the task's
        ``on_transition`` rules block it (an activation rule at ``ritual-execution`` must not
        block ``supersede`` of a never-activated task: the manual closes are escapes from the
        gates, with their own evidence), its condition does not hold, or the taken payload does
        not validate for the task's registered model (the legacy states ``retire`` exists for)
        -- the close proceeds exactly as before the edge was taken for real, deleted by the
        closing commit without ever being written. When the dry take progresses, the edge is
        taken for real (inside the close's transaction) and its write runs the machine's
        checks, ``on_write`` rules included.
        """
        subject = self._closing_edge_subject(task_path, relation_type)
        if subject is None:
            return None
        document, node, status = subject
        try:
            planned = lifecycle.take(self.root, document, node, status, relation=relation_type, dry_run=True)
        except Exception:  # noqa: BLE001 - a take the machine cannot run keeps the untaken close
            return None
        if not planned.progressed:
            return None
        return lifecycle.take(self.root, document, node, status, relation=relation_type)

    def _closing_edge_check(
        self, relation_type: str, payload: dict[str, Any], node: str
    ) -> tuple[ClosureOutcome | None, str | None]:
        """Check an alternative close's declared edge against this task: (refusal, warning).

        When the desk's graph declares the edge, it is taken as ``closeout commit`` takes
        ``task_completes``: it must leave the task's real node, its condition must hold on
        the task payload and its effects must match the packaged declaration (``sets`` and
        ``terminal``); a declared edge that does not hold refuses the close.

        Transition path: a desk seeded before these edges existed has a lifecycle graph that
        does not declare this one. Refusing there would break every existing desk (the full
        ``desk update --apply`` is not a migration step), so the close proceeds exactly as
        before the edges were declared -- judged by the packaged edge's condition alone --
        and returns a warning naming the command that seeds only the lifecycle graph
        (``deskops desk update --apply --only lifecycle``, the ``write_lifecycle_graph``
        piece ``deskops init`` uses). A desk with no lifecycle graph at all (a
        pre-lifecycle desk, the ones ``retire`` exists for) is likewise judged by the
        packaged condition alone, without a warning: there is no graph to seed into yet.
        """
        from deskops.core.models.task_lifecycle import lifecycle_table

        expected = lifecycle_table().edges.get(relation_type)
        if expected is None:  # pragma: no cover - the packaged seeds declare every closing edge
            return ClosureOutcome(1, [f"Closeout edge '{relation_type}' is not declared in the deskops package."]), None
        effective_node = node or lifecycle.entry_node()
        condition = expected.condition
        warning: str | None = None
        if (self.root / ".sldb" / "store.yaml").is_file():
            try:
                manual = lifecycle.transitions_from(self.root, effective_node, manual=True)
            except Exception:  # noqa: BLE001 - an unreadable graph is judged by the packaged edge below
                manual = []
            edge = next((t for t in manual if t.relation_type == relation_type), None)
            if edge is not None:
                condition = edge.condition
                landed = lifecycle.COMPLETE if edge.terminal else edge.target
                seen_status = str(edge.sets.get("status") or "")
                if not edge.terminal or landed != expected.target or seen_status != expected.status:
                    return ClosureOutcome(
                        1,
                        [
                            f"Closeout edge '{relation_type}' in the desk's graph does not match the declared "
                            f"edge (sets status '{seen_status or '-'}', leads to '{landed}'); run "
                            "'deskops desk update --apply --only lifecycle' to restore the managed lifecycle "
                            "seeds, then retry."
                        ],
                    ), None
            elif manual or _leaves_any_edge(self.root, effective_node):
                # The desk has a lifecycle graph but does not declare this edge yet: a seed
                # older than the alternative closes. Close under the packaged declaration
                # (as before the edge was declared) and warn how to seed the graph.
                warning = (
                    f"Warning: closeout edge '{relation_type}' is not declared in this desk's lifecycle "
                    f"graph from '{effective_node}'; the close proceeded under the packaged declaration. "
                    "Seed the lifecycle graph with: "
                    f"deskops desk update --apply --only lifecycle --root {self.root}"
                )
        if condition and not lifecycle.condition_holds(condition, payload):
            return ClosureOutcome(
                1,
                [
                    f"Closeout edge '{relation_type}' condition '{condition}' does not hold "
                    f"(status: '{payload.get('status') or ''}'); the task does not close from here."
                ],
            ), None
        return None, warning

    def _completes_edge_finding(
        self, document: str, task_id: str, node: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        """The error finding for ``task_completes`` not leaving the task's real node: where the
        edge does leave from in the desk's graph and the transitions that lead there."""
        by_node = {name: lifecycle.transitions_from(self.root, name) for name in lifecycle.lifecycle_nodes()}
        source, condition = next(
            (
                (name, t.condition)
                for name, transitions in by_node.items()
                for t in transitions
                if t.relation_type == COMPLETES_EDGE
            ),
            ("", ""),
        )
        path = _transition_path(by_node, node, source) if source else []
        if path:
            route = f"take {' -> '.join(path)} first ('deskops advance task {task_id}')"
        else:
            route = f"the task has no lifecycle path from '{node}' to '{source}'"
        what = (
            f"{COMPLETES_EDGE}" + (f" ({condition})" if condition else "") + f" leaves '{source}', not the "
            f"task's real node '{node}' (status: '{payload.get('status') or ''}'); {route}, then close."
        )
        return {"level": "error", "code": COMPLETES_EDGE_CODE, "subject": document, "what": what}

    # ---------------------------------------------------------------- closeout verify
    def verify_task_closeout(  # noqa: C901  funcion legada compleja
        self,
        task_selector: str,
        *,
        write_receipts: bool = False,
        task_path: Path | None = None,
        run_dir: str | Path | None = None,
        execute_tests: bool = False,
    ) -> dict[str, Any]:
        """Run the closeout fact producers and return the gate envelope.

        With ``write_receipts`` (``deskops closeout verify``), it also writes one pinned
        ``ReviewDoc`` kind ``evidence`` per declared kind the producers verified (CC33a); the
        envelope is the same either way. Read-only callers (the board view, the closing gate)
        leave it off. ``task_path`` is the file a view already resolved: the task record is
        then read once per pass instead of resolving the selector and its payload again.
        With ``run_dir`` (``closeout verify --run-dir``), each ``REQUIRED_EVIDENCE`` file
        missing from it is a blocking finding with the text ``closeout commit`` refuses with.
        Cited Python tests are actually run (N3) when the caller writes receipts
        (``closeout verify``) or asks with ``execute_tests`` (the closing gate): a file
        pytest reports failures for stops counting as tests evidence. Read-only views
        keep the existence-only check and never spawn the test run.
        """
        task_path = (
            Path(task_path).resolve()
            if task_path is not None
            else doc_access.resolve_artifact_selector(
                self.root, "artifact.task", self.desk_root / "tasks", task_selector
            )
        )
        task_path, _, payload = self._ops.task_record(task_selector, path=task_path)
        reference_evidence = self._closeout_reference_evidence(payload)
        changed_files = doc_access.coerce_list(payload.get("files") or [])
        type_facts, extra_facts, unknown, implicit = self.declared_closeout_facts(payload)
        declared = closeout_gates_module.order_evidence_kinds([*type_facts, *extra_facts])

        findings: list[dict[str, str]] = []
        alerts: list[dict[str, str]] = []
        for kind in unknown:
            alerts.append(
                {
                    "code": "unknown_closeout_evidence",
                    "message": f"Declared closeout evidence '{kind}' is not in the vocabulary: "
                    + ", ".join(closeout_gates_module.CLOSEOUT_EVIDENCE_VOCABULARY)
                    + "; it is not verified and does not block closeout.",
                }
            )
        python_changes = [path for path in changed_files if str(path).endswith(".py")]
        if python_changes and "tests" not in declared:
            alerts.append(
                {
                    "code": "python_changes_without_declared_tests",
                    "message": "The task changes Python files ("
                    + ", ".join(python_changes)
                    + ") but did not declare tests as closeout evidence; this does not block closeout.",
                }
            )

        gate_dict: dict[str, Any] = {}
        found: list[str] = []
        ok = True
        link_in_type = "atom" in type_facts or "materialization" in type_facts

        def add_gate(name: str, gate: CloseoutGateReport, found_label: str | None) -> None:
            """A gate of the type's evidence blocks; one the task adds only alerts (DA5, c5)."""
            nonlocal ok
            gate_dict[name] = gate.to_dict()
            if found_label:
                found.append(found_label)
            in_type = link_in_type if name == "atom_or_materialization_link" else name in type_facts
            if in_type:
                findings.extend(gate.findings)
                ok = ok and gate.ok
            elif not gate.ok:
                messages = "; ".join(str(f.get("message") or f.get("code") or "") for f in gate.findings)
                alerts.append(
                    {
                        "code": "added_closeout_evidence_not_verified",
                        "message": f"Closeout evidence '{name}' the task adds to its type was not verified "
                        f"({messages}); "
                        "this does not block closeout.",
                    }
                )

        if "tests" in declared:
            tests = reference_evidence["tests"]
            failed_findings: list[dict[str, str]] = []
            if tests and "tests" in type_facts and (write_receipts or execute_tests):
                failed_refs, failed_findings = self._failed_test_evidence(tests)
                if failed_refs:
                    tests = [ref for ref in tests if ref not in failed_refs]
            add_gate(
                "tests",
                CloseoutGateReport(
                    ok=bool(tests) and not failed_findings,
                    evidence=tests,
                    findings=failed_findings
                    if failed_findings
                    else (
                        []
                        if tests
                        else [
                            {
                                "code": "missing_tests_evidence",
                                "message": "No resolvable test evidence reference found.",
                            }
                        ]
                    ),
                ),
                "tests" if tests and not failed_findings else None,
            )
        if "atom" in declared or "materialization" in declared:
            link_gate = self._closeout_link_gate(payload, changed_files, reference_evidence)
            real_links = [item for item in link_gate.evidence if not item.startswith("knowledge-coverage-exempt")]
            label = None
            if link_gate.ok and real_links:
                label = "atom|materialization"
            elif link_gate.ok:
                label = "atom|materialization (exento: sin atoms locales)"
            add_gate("atom_or_materialization_link", link_gate, label)
        if "commit" in declared:
            commits = reference_evidence["commit"]
            # A <repo-id>:<sha> whose registered root is not on this machine is not found;
            # the gate names why instead of only "no commit".
            references = [str(ref).strip() for ref in doc_access.coerce_list(payload.get("references") or [])]
            missing_roots = [
                {"code": "registered_repository_missing", "message": message}
                for message in self._verify_repository_references(references).missing_commit_roots(references)
            ]
            add_gate(
                "commit",
                CloseoutGateReport(
                    ok=bool(commits),
                    evidence=commits,
                    findings=[]
                    if commits
                    else [
                        {"code": "missing_commit_evidence", "message": "No resolvable commit reference found."},
                        *missing_roots,
                    ],
                ),
                "commit" if commits else None,
            )
        if "document" in declared:
            documents = reference_evidence["document"]
            add_gate(
                "document",
                CloseoutGateReport(
                    ok=bool(documents),
                    evidence=documents,
                    findings=[]
                    if documents
                    else [
                        {
                            "code": "missing_document_evidence",
                            "message": "No existing document (a .md/.rst/.txt/.adoc/.yaml file outside tests/ and "
                            "desk/tasks/) found in references or files.",
                        }
                    ],
                ),
                "document" if documents else None,
            )
        if "external" in declared:
            urls = reference_evidence["external"]
            add_gate(
                "external",
                CloseoutGateReport(
                    ok=bool(urls),
                    evidence=urls,
                    findings=[]
                    if urls
                    else [{"code": "missing_external_evidence", "message": "No http(s) URL found in references."}],
                ),
                "external" if urls else None,
            )

        if run_dir is not None:
            resolved_run_dir = self._resolve_run_dir(run_dir)
            missing_evidence = self.missing_run_evidence(resolved_run_dir)
            if missing_evidence:
                ok = False
                findings.append(
                    {
                        "code": "missing_run_evidence",
                        "message": self.missing_run_evidence_message(resolved_run_dir, missing_evidence),
                    }
                )

        report = {
            "task_id": str(payload.get("id") or task_path.stem),
            "ok": ok,
            "declared": declared,
            "found": found,
            "summary": closeout_gates_module.gate_summary(declared, found),
            "implicit_code": implicit,
            "alerts": alerts,
            "gates": gate_dict,
            "findings": findings,
        }
        if write_receipts:
            self._write_evidence_receipts(task_path, report["task_id"], declared, gate_dict)
        return report

    # ---------------------------------------------------------------- evidence receipts
    def _write_evidence_receipts(
        self, task_path: Path, task_id: str, declared: list[str], gates: dict[str, Any]
    ) -> list[str]:
        """One ``ReviewDoc`` kind ``evidence`` per declared kind, pinned on the task's contract.

        A receipt is skipped when one of the same fact for the task already carries the same
        ``input_sha256``, the same ``verdict`` and an intact anchor (c2); a changed verdict on
        the same input (a gate fixed without touching the fact's items) writes a new one.
        Written by ``create`` plus an unchanged ``update`` in the same transaction, the save
        that pins ``subject`` (c1). A root without a store has no anchors to pin and gets no
        receipts. Returns the review ids written.
        """
        if not doc_access.has_store(self.root):
            return []
        facts = self._evidence_facts(declared, gates)
        if not facts:
            return []
        review_dir = self.desk_root / "reviews" / task_id
        subject = f"doc:{self._task_model(task_path)}:{task_id}"
        actor = self._closeout_identity()
        now = datetime.now(UTC).isoformat()
        not_intact: set[str] | None = None
        pending: list[tuple[str, Path, dict[str, Any]]] = []
        for fact, verdict, items, reason in facts:
            value = "\n".join(items)
            input_sha256 = self._evidence_input_sha256(fact, items)
            same_input = [
                review_id
                for review_id, payload in self._evidence_receipts(review_dir, fact)
                if payload.get("input_sha256") == input_sha256 and payload.get("verdict") == verdict
            ]
            if same_input:
                if not_intact is None:
                    not_intact = self._not_intact_documents()
                if any(review_id not in not_intact for review_id in same_input):
                    continue
            n = len(list(review_dir.glob(f"evidence-{fact}-*.md"))) + 1 if review_dir.exists() else 1
            review_id = f"review-{task_id}-evidence-{fact}-{n}"
            pending.append(
                (
                    review_id,
                    review_dir / f"evidence-{fact}-{n}.md",
                    {
                        "id": review_id,
                        "title": f"Closeout evidence {fact} of {task_id}",
                        "kind": "evidence",
                        "fact": fact,
                        "value": value,
                        "subject": subject,
                        "subject_ref": "",
                        "engine": EVIDENCE_ENGINE,
                        "actor": actor,
                        "run_dir": "",
                        "input_sha256": input_sha256,
                        "output_sha256": "",
                        "verdict": verdict,
                        "reason": reason,
                        "created_at": now,
                        "disposed_at": now,
                        "disposed_by": actor,
                        "summary": f"closeout verify checked {fact}: "
                        + (", ".join(items) if items else "(nothing found)"),
                        "disposition": f"Verdict {verdict}: {reason}",
                        "tags": [],
                    },
                )
            )
        if not pending:
            return []
        review_dir.mkdir(parents=True, exist_ok=True)
        with doc_access.desk_transaction(self.root) as tx:
            for review_id, path, payload in pending:
                # `create` pins `subject` with the task's contract hash (GO07).
                tx.create("ReviewDoc", review_id, payload, doc_access.relative_path(self.root, path))
        return [review_id for review_id, _, _ in pending]

    def _evidence_facts(self, declared: list[str], gates: dict[str, Any]) -> list[tuple[str, str, list[str], str]]:  # noqa: C901
        """``(fact, verdict, value items, reason)`` per declared kind, from the gates verify ran.

        Accepted when the kind's producer found evidence, rejected with the gate's finding
        message otherwise (b1, r7). ``value`` items are sorted, paths POSIX relative to the
        root (r2). The link gate gives an ``atom`` receipt for atom links and a
        ``materialization`` receipt for materialization links (r4).
        """
        facts: list[tuple[str, str, list[str], str]] = []

        def add(fact: str, ok: bool, items: list[str], findings: list[dict[str, str]]) -> None:
            items = sorted(set(items))
            if ok and items:
                facts.append((fact, "accepted", items, f"verified: {fact} " + "\n".join(items)))
                return
            messages = [str(item.get("message") or item.get("code") or "") for item in findings]
            facts.append((fact, "rejected", items, "; ".join(m for m in messages if m) or f"no {fact} evidence found"))

        for fact in ("tests", "commit", "document", "external"):
            gate = gates.get(fact)
            if fact not in declared or gate is None:
                continue
            evidence = [str(item) for item in gate.get("evidence") or []]
            if fact == "commit":
                qualified = self._verify_repository_references(evidence)
                local = self._ops.closeout_gates
                items = [sha for sha in (qualified.full_commit_sha(ref, local) for ref in evidence) if sha]
            elif fact == "external":
                items = [item.strip() for item in evidence]
            else:
                items = [self._normalized_reference(item) for item in evidence]
            add(fact, bool(gate.get("ok")), items, gate.get("findings") or [])

        link = gates.get("atom_or_materialization_link")
        if link is not None:
            atoms, materializations = self._link_documents([str(item) for item in link.get("evidence") or []])
            ok = bool(link.get("ok"))
            findings = link.get("findings") or []
            if ok:
                for fact, ids in (("atom", atoms), ("materialization", materializations)):
                    if ids and fact in declared:
                        add(fact, True, ids, findings)
                if not atoms and not materializations and ("atom" in declared or "materialization" in declared):
                    # Exempt or follow-up-only coverage names no linking document: the gate
                    # passed, so an accepted atom receipt records why (b3) and the rule's
                    # atom|materialization clause needs no special case.
                    reasons = [str(item) for item in link.get("evidence") or []] or ["no changed file needs a link"]
                    add("atom", True, ["exempt: " + "; ".join(reasons)], findings)
            else:
                rejected = [fact for fact, ids in (("atom", atoms), ("materialization", materializations)) if ids]
                rejected = [fact for fact in rejected if fact in declared] or [
                    next(fact for fact in ("atom", "materialization") if fact in declared)
                ]
                for fact in rejected:
                    add(fact, False, atoms if fact == "atom" else materializations, findings)
        order = list(closeout_gates_module.CLOSEOUT_EVIDENCE_VOCABULARY)
        return sorted(facts, key=lambda item: order.index(item[0]))

    def _link_documents(self, evidence: list[str]) -> tuple[list[str], list[str]]:
        """The ids of the atoms and materializations a link-gate evidence list names."""
        atoms: list[str] = []
        materializations: list[str] = []
        for item in evidence:
            if item.startswith("graph:") and "->atom:" in item:
                atoms.append(item.rsplit("->atom:", 1)[1])
            elif item.startswith("atom-doc:"):
                atoms.append(Path(item.removeprefix("atom-doc:")).stem)
            elif item.startswith("atom-cites:"):
                atoms.append(item.removeprefix("atom-cites:").split(" -> ", 1)[0])
            elif item.startswith("materialization:") and "->" in item:
                materializations.append(
                    item.removeprefix("materialization:").split("->", 1)[0].removeprefix("materialization:")
                )
            elif reference_points_to_atom(self.root, item):
                candidate = item.split("::", 1)[0].strip()
                atoms.append(Path(candidate).stem if candidate.endswith(".md") else candidate.removeprefix("atom:"))
        return atoms, materializations

    def _normalized_reference(self, reference: str) -> str:
        """A reference with its path POSIX-relative to the root, keeping a ``::node`` suffix."""
        text = reference.strip()
        if text.startswith("pytest "):
            return text
        path_text, sep, node = text.partition("::")
        relative = self._normalize_repo_relative_path(path_text)
        return (relative + sep + node) if relative else text

    def _evidence_input_sha256(self, fact: str, items: list[str]) -> str:
        """sha256 of ``fact\nvalue\n`` and, per file of value in order, ``path\nsha256\n`` (r3)."""
        data = f"{fact}\n" + "\n".join(items) + "\n"
        if fact != "commit" and fact != "external":
            for item in items:
                path_text = item.split("::", 1)[0]
                path = self.root / path_text
                if fact in {"atom", "materialization"} or not path_text or not path.is_file():
                    continue
                data += f"{path_text}\n{hashlib.sha256(path.read_bytes()).hexdigest()}\n"
        return hashlib.sha256(data.encode("utf-8")).hexdigest()

    def _cited_commit_evidence(self, task_id: str, task_path: Path) -> tuple[list[str], set[str]]:
        """The task's commit citations: lowercase-hex ``references`` items of 7+ characters,
        and the full shas of its accepted ``evidence-commit`` receipts.

        ``closeout commit`` never amends a HEAD the task cites this way: rewriting it would
        leave the receipt and the reference naming an unreachable commit.
        """
        refs: list[str] = []
        try:
            payload = doc_access.read_doc(task_path, TaskDoc)
        except Exception:  # noqa: BLE001 - an unreadable task cites nothing
            payload = {}
        for item in doc_access.coerce_list(payload.get("references") or []):
            ref = str(item).strip()
            if len(ref) >= 7 and all(char in "0123456789abcdef" for char in ref):
                refs.append(ref)
        receipts: set[str] = set()
        for _, receipt in self._evidence_receipts(self.desk_root / "reviews" / task_id, "commit"):
            if receipt.get("verdict") != "accepted":
                continue
            for line in str(receipt.get("value") or "").splitlines():
                if line.strip():
                    receipts.add(line.strip())
        return refs, receipts

    def _head_is_cited(self, refs: list[str], receipts: set[str]) -> bool:
        """Whether HEAD's full sha starts with a cited reference or equals a receipt value."""
        if not refs and not receipts:
            return False
        head = self._git_text("rev-parse", "HEAD", check=False)
        if not head:
            return False
        return head in receipts or any(head.startswith(ref) for ref in refs)

    def _evidence_receipts(self, review_dir: Path, fact: str) -> list[tuple[str, dict[str, Any]]]:
        if not review_dir.is_dir():
            return []
        from deskops.core.models.review import ReviewDoc

        receipts: list[tuple[str, dict[str, Any]]] = []
        for path in sorted(review_dir.glob(f"evidence-{fact}-*.md")):
            try:
                payload = doc_access.read_doc(path, ReviewDoc)
            except Exception:  # noqa: BLE001 - an unreadable receipt is never a match
                continue
            if payload.get("kind") == "evidence" and payload.get("fact") == fact:
                receipts.append((str(payload.get("id") or path.stem), payload))
        return receipts

    def _not_intact_documents(self) -> set[str]:
        """Ids of the store documents with an anchor that is not intact (r5: check_doc_anchors)."""
        from sldb.api.anchors.check_doc_anchors import check_doc_anchors

        from deskops.core.paths import package_pythonpath

        findings = check_doc_anchors(doc_access.store_path(self.root), pythonpath=package_pythonpath())
        return {str(finding.subject).rsplit(":", 1)[-1] for finding in findings}

    def _task_model(self, task_path: Path) -> str:
        """The typed model the store tracks the task under (``TaskCodeDoc``, ...), as review does."""
        from sldb.api.stores.doc_status import doc_status

        try:
            status = doc_status(doc_access.store_path(self.root), self._relative(task_path))
        except Exception:  # noqa: BLE001 - an untracked task anchors on the base model
            return "TaskDoc"
        return (status.model or "TaskDoc") if status.exists else "TaskDoc"

    def _closeout_identity(self) -> str:
        from deskops.core.config import DeskConfig

        identity = (DeskConfig.load(self.desk_root).project_identity or "").strip()
        return identity if identity and identity != "unknown-project" else self.root.name

    def build_closeout_graph_context(self) -> CloseoutGraph:
        """The closeout graph context, shared by every task read inside a read snapshot."""
        snapshot = self._ops.snapshot
        if snapshot is None:
            return self._ops.closeout_gates.build_closeout_graph_context()
        if snapshot.graph_context is None:
            snapshot.graph_context = self._ops.closeout_gates.build_closeout_graph_context()
        return snapshot.graph_context

    def declared_closeout_facts(self, payload: dict[str, Any]) -> tuple[list[str], list[str], list[str], bool]:
        """``(type facts, facts the task adds, unknown kinds, implicit)``: the evidence facts the
        task closes with, as ``verify`` checks them and its receipts (``fact``) record them. The
        type's facts block; the added ones only alert; an unknown kind is outside the vocabulary.
        ``goldens`` is a review receipt the closeout rule reads directly (``deskops review record
        --kind goldens``), not a fact, so it is not among them."""
        type_kinds, extras, implicit = self._declared_closeout_evidence(payload)
        vocabulary = closeout_gates_module.CLOSEOUT_EVIDENCE_VOCABULARY
        unknown = [kind for kind in extras if kind not in vocabulary]
        type_facts = [kind for kind in type_kinds if kind in vocabulary]
        return type_facts, [kind for kind in extras if kind not in unknown], unknown, implicit

    def _declared_closeout_evidence(self, payload: dict[str, Any]) -> tuple[list[str], list[str], bool]:
        """``(type kinds, kinds the task adds, implicit)`` of the evidence the task closes with.

        The type's kinds come from its packaged closeout RuleDoc through the
        task's registered model (a desk subtype reads its nearest factory ancestor's); the
        task's own ``closeout_evidence`` only adds kinds, never removes one (DA5). A task whose
        type resolves to no factory type is gated as code; ``implicit`` says it has no
        ``task_type`` (a task that predates types, which the ``rule-closeout-alert-implicit-code``
        rule names when it is written).
        """
        declared = declared_evidence_list(payload.get("closeout_evidence"))
        task_type = str(payload.get("task_type") or "").strip()
        registry = self._ops.registered_task_types()
        type_model = registry.get(task_type) or registry.get(canonical_task_type_name(task_type))
        kinds = closeout_evidence_kinds(type_model) if type_model is not None else None
        type_kinds = list(kinds if kinds is not None else closeout_gates_module.CODE_EVIDENCE)
        extras = [kind for kind in dict.fromkeys(declared) if kind not in type_kinds]
        return type_kinds, extras, not task_type

    def _closeout_reference_evidence(self, payload: dict[str, Any]) -> dict[str, list[str]]:
        local = self._ops.closeout_gates
        references = [str(ref).strip() for ref in doc_access.coerce_list(payload.get("references") or [])]
        qualified = self._verify_repository_references(references)
        own_task_id = str(payload.get("id") or "")
        return local.closeout_reference_evidence(
            payload,
            points_to_atom=lambda reference: reference_points_to_atom(self.root, reference),
            points_to_routed_follow_up=lambda reference: self._reference_points_to_routed_follow_up(
                reference, own_task_id=own_task_id
            ),
            points_to_commit=lambda reference: qualified.points_to_commit(reference, local),
        )

    def _nearest_project_dir(self, relative: str) -> Path | None:
        """Directory of the closest ``pyproject.toml`` with a ``[project]`` table above a
        cited test file, walking up to (and including) the repository root; ``None`` when
        no such project contains the file. A tool-only ``pyproject.toml`` (no ``[project]``)
        does not stop the walk: it declares no environment to run the test with."""
        boundary = self.root.resolve()
        directory = (boundary / relative).parent
        while True:
            candidate = directory / "pyproject.toml"
            if candidate.is_file():
                try:
                    with candidate.open("rb") as stream:
                        if "project" in tomllib.load(stream):
                            return directory
                except (OSError, tomllib.TOMLDecodeError):
                    pass
            if directory == boundary or directory.parent == directory:
                return None
            directory = directory.parent

    def _cited_test_argv(self, relative: str) -> list[str]:
        """Argv that runs a cited test file with the environment of the project containing it.

        When a ``uv`` binary is available and a project (a ``pyproject.toml`` with a
        ``[project]`` table) contains the file, the test runs through that project's
        environment -- ``uv run --project <dir> --with pytest pytest ...`` -- so a
        dependency the project declares (its own dev group, or the package itself) is
        importable and the verifier's own interpreter is never required to carry pytest.
        Without ``uv`` or without a containing project, the historical
        ``<this interpreter> -m pytest`` form is kept."""
        pytest_args = ["-q", "-p", "no:cacheprovider", "--no-header", relative]
        project_dir = self._nearest_project_dir(relative)
        uv = shutil.which("uv") if project_dir is not None else None
        if project_dir is not None and uv:
            return [uv, "run", "--project", str(project_dir), "--with", "pytest", "pytest", *pytest_args]
        return [sys.executable, "-m", "pytest", *pytest_args]

    def _failed_test_evidence(self, tests: list[str]) -> tuple[set[str], list[dict[str, str]]]:
        """``(refs whose cited Python test ran red, findings)`` for the tests gate (N3).

        Each cited ``.py`` test file is run once with pytest through the injected
        process runner, with the environment of the project that contains the file
        (see ``_cited_test_argv``), a timeout of ``CITED_TEST_TIMEOUT_SECONDS`` and
        ``CITED_TEST_RUN_ENV`` set in the child's environment, so a verify the cited
        test itself spawns does not re-run the cited tests (unbounded recursion).
        A real failure verdict (exit 1) removes the reference and a timeout is
        reported as ``tests_timeout``: exit 0 passes, and any other inconclusive
        run keeps the existence evidence (no runner, a collection error or no
        tests collected, a nested verify already inside a cited-test run, or a
        candidate that is not a Python file in this repository) -- the diagnostic
        behind N3 is that nobody read the tester's result, not that every cited
        file must be runnable by this verifier."""
        if self._runner is None or os.environ.get(CITED_TEST_RUN_ENV):
            return set(), []
        gates = self._ops.closeout_gates
        verdicts: dict[str, ProcessResult] = {}
        failed_refs: set[str] = set()
        timed_out_refs: set[str] = set()
        findings: list[dict[str, str]] = []
        for reference in tests:
            for candidate in gates._test_path_candidates(reference):
                relative = self._normalize_repo_relative_path(candidate)
                if relative is None or not relative.endswith(".py"):
                    continue
                result = verdicts.get(relative)
                if result is None:
                    result = self._runner.run(
                        self._cited_test_argv(relative),
                        cwd=self.root,
                        stdin_devnull=True,
                        timeout=CITED_TEST_TIMEOUT_SECONDS,
                        env={**os.environ, CITED_TEST_RUN_ENV: "1"},
                    )
                    verdicts[relative] = result
                if result.timed_out and reference not in timed_out_refs:
                    timed_out_refs.add(reference)
                    findings.append(
                        {
                            "code": "tests_timeout",
                            "message": f"Cited test run timed out after {CITED_TEST_TIMEOUT_SECONDS}s: "
                            f"{reference} ({relative})",
                        }
                    )
                if result.returncode == 1 and reference not in failed_refs:
                    failed_refs.add(reference)
                    tail = " ".join((result.stdout + result.stderr).split())[-600:]
                    findings.append(
                        {
                            "code": "tests_failed",
                            "message": f"Cited test run failed: {reference} ({relative})"
                            + (f": {tail}" if tail else ""),
                        }
                    )
        return failed_refs, findings

    def _closeout_link_gate(  # noqa: C901  funcion legada compleja
        self,
        payload: dict[str, Any],
        changed_files: list[str],
        reference_evidence: dict[str, list[str]],
    ) -> CloseoutGateReport:
        evidence = list(reference_evidence["atom"])
        findings: list[dict[str, str]] = []
        has_local_atoms = any(
            path.is_file()
            for path in (self.desk_root / "atoms").rglob(doc_access.artifact_glob_pattern("artifact.atom"))
        )
        if not has_local_atoms:
            evidence.append("knowledge-coverage-exempt: no local atom documents")
        graph_context = self.build_closeout_graph_context()
        declared_atoms = self._declared_atom_texts(reference_evidence["atom"])

        for raw_path in changed_files:
            relative_path = self._normalize_repo_relative_path(raw_path)
            if relative_path is None:
                findings.append(
                    {
                        "code": "changed_file_missing",
                        "path": str(raw_path),
                        "message": "Changed file path does not resolve inside the repository.",
                    }
                )
                continue

            source_finding = self._generated_artifact_source_finding(relative_path)
            if source_finding is not None:
                findings.append(source_finding)

            file_evidence = self._changed_file_link_evidence(relative_path, graph_context)
            file_evidence.extend(self._skill_guard_test_evidence(relative_path, graph_context))
            if not file_evidence:
                file_evidence = self._declared_atom_citation_evidence(relative_path, declared_atoms)
            if file_evidence:
                evidence.extend(file_evidence)
                continue

            if reference_evidence["follow_up"]:
                for follow_up in reference_evidence["follow_up"]:
                    evidence.append(f"follow-up:{follow_up} -> {relative_path}")
                continue

            if not has_local_atoms:
                continue

            findings.append(
                {
                    "code": "missing_changed_file_link",
                    "path": relative_path,
                    "message": "Changed file has no atom/materialization link and no routed follow-up reference. "
                    "Accepted links: an atom declared in the task's atoms or references whose provenance or text "
                    "cites this path (or a directory containing it), a graph edge from the file to an atom, or a "
                    "materialization whose target_identity is the file; a routed follow-up is a task:<id>, "
                    "issue:<id> or desk/tasks|desk/drawer .md path in references.",
                }
            )

        if has_local_atoms and not changed_files and not reference_evidence["atom"]:
            findings.append(
                {
                    "code": "missing_atom_or_materialization_link",
                    "message": "No atom reference or changed-file materialization coverage found.",
                }
            )

        return CloseoutGateReport(ok=not findings, evidence=self._dedupe_preserve_order(evidence), findings=findings)

    def _declared_atom_texts(self, atom_refs: list[str]) -> dict[str, str]:
        """{atom id: document text} of the atoms the task declares (``atoms`` or atom references)."""
        atoms_dir = self.desk_root / "atoms"
        texts: dict[str, str] = {}
        for ref in atom_refs:
            candidate = str(ref).strip().split("::", 1)[0]
            path: Path | None = None
            if candidate.endswith(".md"):
                direct = Path(candidate) if Path(candidate).is_absolute() else self.root / candidate
                path = direct if direct.is_file() else None
            else:
                atom_id = candidate.removeprefix("atom:")
                path = next((item for item in atoms_dir.rglob(f"{atom_id}.md") if item.is_file()), None)
            if path is None or path.stem in texts:
                continue
            try:
                texts[path.stem] = path.read_text(encoding="utf-8")
            except OSError:
                continue
        return texts

    @staticmethod
    def _declared_atom_citation_evidence(relative_path: str, declared_atoms: dict[str, str]) -> list[str]:
        """``atom-cites:<atom> -> <path>`` for each declared atom whose text cites the path.

        Any file type counts. The atom may cite the path itself (a deeper path under a changed
        directory too) or a directory of at least two parts that contains it.
        """
        parts = relative_path.split("/")
        patterns = [re.compile(r"(?<![\w./-])" + re.escape(relative_path) + r"(?![\w-]|\.\w)")]
        for depth in range(len(parts) - 1, 1, -1):
            directory = re.escape("/".join(parts[:depth]))
            patterns.append(re.compile(r"(?<![\w./-])" + directory + r"/?(?![\w/-]|\.\w)"))
        return [
            f"atom-cites:{atom_id} -> {relative_path}"
            for atom_id, text in declared_atoms.items()
            if any(pattern.search(text) for pattern in patterns)
        ]

    def _reference_points_to_routed_follow_up(self, reference: str, *, own_task_id: str = "") -> bool:
        candidate = reference.strip()
        if not candidate:
            return False
        # N11: a reference to the task itself is not a routed follow-up: it would
        # exempt every changed file from the link gate in the task's own closeout.
        if own_task_id and self._reference_is_own_task(candidate, own_task_id):
            return False
        if candidate.startswith(("task:", "issue:")):
            return self._reference_points_to_existing_route(candidate)
        if candidate.endswith(".md"):
            path = Path(candidate.split("::", 1)[0])
            if not path.is_absolute():
                path = self.root / path
            return path.exists() and any(
                self._resolved_is_under(path, self.root / relative)
                for relative in ("desk/tasks", "desk/drawer/issues", "desk/drawer/tasks")
            )
        return False

    def _reference_is_own_task(self, reference: str, own_task_id: str) -> bool:
        """Whether ``reference`` names the task ``own_task_id`` (``task:<id>`` or its desk/tasks path)."""
        candidate = reference.strip()
        if candidate.startswith("task:"):
            identifier = candidate.removeprefix("task:").split("::", 1)[0].strip()
            return identifier == own_task_id or Path(identifier).stem == own_task_id
        path_text = candidate.split("::", 1)[0].strip()
        if not path_text.endswith(".md"):
            return False
        path = Path(path_text)
        if not path.is_absolute():
            path = self.root / path
        return path.resolve() == (self.desk_root / "tasks" / f"{own_task_id}.md").resolve()

    def _reference_points_to_existing_route(self, reference: str) -> bool:
        kind, _, identifier = reference.partition(":")
        if not identifier:
            return False
        if kind == "task":
            return any(path.stem == identifier for path in (self.desk_root / "tasks").glob("task-*.md"))
        if kind == "issue":
            return any(path.stem == identifier for path in (self.desk_root / "drawer" / "issues").rglob("issue-*.md"))
        return False

    def _changed_file_link_evidence(self, relative_path: str, graph_context: CloseoutGraph) -> list[str]:
        evidence: list[str] = []
        path = self.root / relative_path
        if path.suffix == ".md" and self._resolved_is_under(path, self.desk_root / "atoms"):
            evidence.append(f"atom-doc:{relative_path}")
        node_id = graph_context.node_id(relative_path)
        for edge in graph_context.edges_around(node_id) if node_id is not None else []:
            if edge.source_id == node_id and edge.target_id.startswith("atom:"):
                evidence.append(f"graph:{node_id}->{edge.target_id}")
            if edge.target_id == node_id and edge.source_id.startswith("materialization:"):
                if edge.source_id in graph_context.invalid_materializations:
                    continue
                evidence.append(f"materialization:{edge.source_id}->{relative_path}")
        # A declared target the graph has no node for (a directory) covers the files under it.
        for materialization_id, target in self._directory_materialization_targets(graph_context):
            if target_covers(target, relative_path):
                evidence.append(f"materialization:{materialization_id}->{relative_path}")
        return self._dedupe_preserve_order(evidence)

    def _directory_materialization_targets(self, graph_context: CloseoutGraph) -> list[tuple[str, str]]:
        """Materializations whose declared ``target_identity`` is not a graph node, with that target.

        The graph only makes a node of a declared target that is a file, so a directory
        target is reported missing and its materialization lands in
        ``invalid_materializations``. Such a materialization still covers the files under
        its target (``target_covers``) when its only missing reference is that target
        (compared without a node-kind prefix such as ``test_file:``);
        any other missing reference (an unknown source atom) keeps it invalid.
        """
        cached = getattr(self, "_directory_targets_cache", None)
        if cached is not None and cached[0] is graph_context:
            return cached[1]
        targets: list[tuple[str, str]] = []
        invalid = set(getattr(graph_context, "invalid_materializations", ()) or ())
        graph = getattr(graph_context, "graph", None)
        for materialization_id in sorted(getattr(graph_context, "invalid_materializations", ()) or ()):
            missing = list(graph.missing_from(materialization_id)) if graph is not None else []
            if not missing:
                continue
            declared = self._materialization_target_identity(missing[0].provenance_path)
            if not declared:
                continue
            if all(_missing_target_path(entry.target_id) == declared for entry in missing):
                targets.append((materialization_id, declared))
        # With a sldb that makes an existing directory a graph node the materialization is
        # valid, so it is not in ``invalid_materializations``; its declared target is still a
        # directory that covers the files under it.
        seen = {materialization_id for materialization_id, _ in targets}
        for into in (getattr(graph_context, "_materialization_edges_to", None) or {}).values():
            for edge in into:
                source = edge.source_id
                if source in seen or source in invalid:
                    continue
                declared = self._materialization_target_identity(getattr(edge, "provenance_path", None))
                if declared and (self.root / declared).is_dir():
                    seen.add(source)
                    targets.append((source, declared))
        targets.sort()
        self._directory_targets_cache = (graph_context, targets)
        return targets

    def _materialization_target_identity(self, provenance_path: str | None) -> str:
        """The normalized ``target_identity`` a materialization document declares, or ``""``."""
        if not provenance_path:
            return ""
        return _declared_target_identity(self.root / provenance_path)

    def _skill_guard_test_evidence(self, relative_path: str, graph_context: CloseoutGraph) -> list[str]:
        """Evidence for a changed skill file covered by an atom-linked guard test.

        Skill Markdown files are not graph nodes. A changed skill file is linked
        only when a test that reads its skill tree (and names ``SKILL.md``) is
        itself linked to an atom or to a valid materialization.
        """
        matching_prefix = next(
            (prefix for prefix in SKILL_TREE_PREFIXES if relative_path.startswith(prefix)),
            None,
        )
        if matching_prefix is None:
            return []

        tree_token = matching_prefix.rstrip("/")
        evidence: list[str] = []
        for test_path in self._atom_linked_test_paths(graph_context):
            if not test_path.startswith("tests/"):
                continue
            path = self.root / test_path
            if not path.is_file():
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except OSError:
                continue
            if "SKILL.md" not in text:
                continue
            if tree_token not in text and relative_path not in text:
                continue
            evidence.append(f"guard-test:{test_path} -> {relative_path}")
        return self._dedupe_preserve_order(evidence)

    @staticmethod
    def _atom_linked_test_paths(graph_context: CloseoutGraph) -> list[str]:
        test_node_ids: set[str] = set()
        for edge in graph_context.test_link_edges():
            if edge.source_id.startswith("test_file:") and edge.target_id.startswith("atom:"):
                test_node_ids.add(edge.source_id)
            if edge.target_id.startswith("test_file:") and edge.source_id.startswith("materialization:"):
                if edge.source_id in graph_context.invalid_materializations:
                    continue
                test_node_ids.add(edge.target_id)
        return sorted(node_id.removeprefix("test_file:") for node_id in test_node_ids)

    def _generated_artifact_source_finding(self, relative_path: str) -> dict[str, str] | None:
        # Goldens and test fixtures are independent artifacts, not renderings of a sibling source.
        if relative_path.split("/")[:2] == ["tests", "fixtures"]:
            return None
        path = self.root / relative_path
        sibling = self._find_generated_artifact_source_sibling(path)
        if sibling is None or not path.exists() or path.suffix not in {".md", ".json"}:
            return None
        if self._declares_materialization_sources(path):
            return None
        return {
            "code": "generated_artifact_missing_declared_sources",
            "path": relative_path,
            "message": f"Rendered artifact has sibling source {sibling.name} but does not declare source_atoms or "
            f"provenance.",
        }

    @staticmethod
    def _find_generated_artifact_source_sibling(path: Path) -> Path | None:
        for suffix in (".mmd", ".yaml", ".yml"):
            sibling = path.with_suffix(suffix)
            if sibling != path and sibling.exists():
                return sibling
        return None

    @staticmethod
    def _declares_materialization_sources(path: Path) -> bool:
        if path.suffix not in {".md", ".yaml", ".yml", ".json"}:
            return False
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return False
        if path.suffix == ".json":
            try:
                loaded = json.loads(text)
            except json.JSONDecodeError:
                return False
            if not isinstance(loaded, dict):
                return False
            return bool(loaded.get("source_atoms") or loaded.get("provenance"))
        loaded = _frontmatter(text)
        return bool(loaded.get("source_atoms") or loaded.get("provenance"))

    def _normalize_repo_relative_path(self, raw_path: str) -> str | None:
        candidate = Path(str(raw_path).split("::", 1)[0].strip())
        if not candidate:
            return None
        if not candidate.is_absolute():
            candidate = (self.root / candidate).resolve()
        else:
            candidate = candidate.resolve()
        try:
            return candidate.relative_to(self.root).as_posix()
        except ValueError:
            return None

    @staticmethod
    def _dedupe_preserve_order(values: list[str]) -> list[str]:
        result: list[str] = []
        seen: set[str] = set()
        for value in values:
            if value in seen:
                continue
            seen.add(value)
            result.append(value)
        return result

    @staticmethod
    def _resolved_is_under(path: Path, parent: Path) -> bool:
        try:
            path.resolve().relative_to(parent.resolve())
            return True
        except ValueError:
            return False

    def _depends_on_referrers(self, task_id: str, task_path: Path) -> list[Path]:
        """Every other task in ``desk/tasks/`` whose ``depends_on`` names ``task_id`` (a macro citing it)."""
        tasks_dir = self.desk_root / "tasks"
        found: list[Path] = []
        if not tasks_dir.is_dir():
            return found
        for path in sorted(tasks_dir.glob("task-*.md")):
            if path.resolve() == task_path.resolve():
                continue
            try:
                payload = _frontmatter(path.read_text(encoding="utf-8"))
            except (OSError, ValueError, yaml.YAMLError):
                continue
            if task_id in doc_access.coerce_list(payload.get("depends_on") or []):
                found.append(path)
        return found

    @staticmethod
    def _without_depends_on(text: str, task_id: str) -> str:  # noqa: C901  funcion legada compleja
        """``text`` without ``task_id`` in the frontmatter ``depends_on`` block list.

        Only the block form (``- <id>`` lines under the key) is edited; an inline list is
        left to ``rewrite_referrers``, which handles the store-backed desks.
        """
        lines = text.splitlines(keepends=True)
        if not lines or lines[0].strip() != "---":
            return text
        in_depends = False
        changed = False
        kept: list[str] = [lines[0]]
        for line in lines[1:]:
            if line.strip() == "---":
                in_depends = False
                kept.append(line)
                continue
            if line.startswith("depends_on:"):
                in_depends = True
                kept.append(line)
                continue
            if in_depends and line[:1] not in ("-", " ", "\t") and line.strip():
                in_depends = False
            if (
                in_depends
                and line.strip().lstrip("-").strip().strip("'\"") == task_id
                and line.lstrip().startswith("-")
            ):
                changed = True
                continue
            kept.append(line)
        if not changed:
            return text
        # A block list with no entries left becomes an explicit empty list.
        result: list[str] = []
        for index, line in enumerate(kept):
            if line.startswith("depends_on:") and line.rstrip("\n").rstrip() == "depends_on:":
                following = kept[index + 1].strip() if index + 1 < len(kept) else ""
                if not (following.startswith("- ") or following == "-"):
                    result.append("depends_on: []\n")
                    continue
            result.append(line)
        return "".join(result)

    def _task_path(self, task_id: str) -> Path:
        try:
            return doc_access.resolve_glob(self.root, self.desk_root / "tasks", task_id)
        except FileNotFoundError:
            return self.desk_root / "tasks" / f"{task_id}.md"

    def _default_subject(self, task_id: str, task_path: Path | None = None) -> str:
        """Name the task file, so ``git log`` says what closed, not just its id."""
        path = task_path or self._task_path(task_id)
        return f"closeout: {path.stem}"

    def _board_routes(self, board_path: Path, task_id: str, task_path: Path) -> bool:
        """Computed routing: the task routes when its file lives in the Board's own directory.

        The board list is calculated from the task files under `desk/tasks/`, so no Board
        document has to name the task; a task elsewhere (the drawer) does not route here.
        """
        if not board_path.is_file():
            return False
        resolved = task_path.resolve()
        return (
            resolved.is_relative_to(board_path.resolve().parent)
            and resolved.suffix == ".md"
            and resolved.name != "Board.md"
            and not resolved.name.startswith("board-")
        )

    def _board_document_paths(self) -> list[Path]:
        """The Board documents: the seeded ``Board.md`` and any ``board-*.md`` beside it."""
        tasks_dir = self.desk_root / "tasks"
        candidates = [tasks_dir / "Board.md", *sorted(tasks_dir.glob("board-*.md"))]
        return [path for path in dict.fromkeys(candidates) if path.is_file()]

    @staticmethod
    def _names_closed_task(ref: Any, closed: set[tuple[str, str, str]]) -> bool:
        """Whether a Board ``tasks`` entry names one of the closed task files.

        Entries appear as the repo-relative path (``desk/tasks/task-x.md``), the file
        name or the bare stem/id; a path from another directory naming a like-named file
        is not this task's route.
        """
        text = str(ref or "").strip().strip("`'\"")
        if not text:
            return False
        name = Path(text).name
        for rel, file_name, stem in closed:
            if text in {rel, file_name, stem} or text.endswith(f"/{rel}"):
                return True
            if name == file_name and ("/" not in text or "/tasks/" in text or text.startswith("tasks/")):
                return True
        return False

    def _purge_closed_tasks_from_boards(self, task_paths: list[Path]) -> dict[Path, bytes]:
        """Drop the closed tasks' routes from every Board document, in this transaction.

        The computed board unroutes a deleted task file by itself, but the legacy
        ``BoardDoc.tasks`` list (and a phase's ``tasks``) kept naming the dead file.
        Returns the pre-edit bytes of each rewritten board so a failed close can
        restore them byte for byte; a board that does not name a closed task is
        left untouched (and out of the closing commit).
        """
        closed = {(self._relative(path), path.name, path.stem) for path in task_paths}
        backups: dict[Path, bytes] = {}
        for board_path in self._board_document_paths():
            try:
                payload = doc_access.read_doc(board_path, BoardDoc)
            except Exception as exc:  # noqa: BLE001 - a board the model cannot read is reported, not edited
                print(
                    f"Warning: {board_path.name} still lists the closed task: could not read it as BoardDoc ({exc}).",
                    file=sys.stderr,
                )
                continue
            original = board_path.read_bytes()
            if payload is not None:
                kept_tasks = [ref for ref in payload.get("tasks") or [] if not self._names_closed_task(ref, closed)]
                phases = payload.get("phases") or []
                kept_phases = [
                    {
                        **phase,
                        "tasks": [ref for ref in phase.get("tasks") or [] if not self._names_closed_task(ref, closed)],
                    }
                    for phase in phases
                ]
                if kept_tasks == list(payload.get("tasks") or []) and kept_phases == phases:
                    continue
                payload["tasks"] = kept_tasks
                payload["phases"] = kept_phases
                try:
                    doc_access.write_doc(self.root, board_path, BoardDoc, payload)
                    backups[board_path] = original
                    continue
                except Exception as exc:  # noqa: BLE001 - a board the model cannot rewrite is reported, not edited
                    board_path.write_bytes(original)
                    print(
                        f"Warning: {board_path.name} still lists the closed task: "
                        f"could not rewrite it as BoardDoc ({exc}).",
                        file=sys.stderr,
                    )
        return backups

    def _sldb_snapshot(self) -> dict[str, tuple[str, str | None]]:
        """Path -> (porcelain status code, content sha256) for everything under ``.sldb``.

        Untracked files are listed one by one. The hash tells a file the close rewrote
        from one that merely sat there changed (same code, different bytes).
        """
        result = self._run_git(["git", "status", "--porcelain", "-z", "--untracked-files=all", "--", ".sldb"])
        entries = result.stdout.split("\0")
        snapshot: dict[str, tuple[str, str | None]] = {}
        index = 0
        while index < len(entries):
            entry = entries[index]
            index += 1
            if len(entry) < 4:
                continue
            code, path = entry[:2], entry[3:]
            if code[0] in "RC":
                index += 1  # the origin path follows a rename/copy entry
            try:
                digest: str | None = hashlib.sha256((self.root / path).read_bytes()).hexdigest()
            except OSError:
                digest = None
            snapshot[path] = (code, digest)
        return snapshot

    def _restore_index(self, commit_paths: list[str], task_rel: str) -> None:
        for path in dict.fromkeys([*commit_paths, task_rel]):
            self._git_text("restore", "--staged", "--", path, check=False)

    def _relative(self, path: Path) -> str:
        try:
            return path.relative_to(self.root).as_posix()
        except ValueError:
            return path.as_posix()

    def _git_path(self, path: str) -> str:
        """Translate a desk-root-relative path to a Git tree path."""
        result = self._run_git(["git", "rev-parse", "--show-prefix"])
        prefix = result.stdout.strip() if result.returncode == 0 else ""
        return f"{prefix}{path}" if prefix else path

    @staticmethod
    def _is_under(path: Path, parent: Path) -> bool:
        try:
            path.relative_to(parent.resolve())
            return True
        except ValueError:
            return False

    def _in_head(self, path: str) -> bool:
        """Whether `path` is already committed in HEAD."""
        return self._run_git(["git", "cat-file", "-e", f"HEAD:{self._git_path(path)}"]).returncode == 0

    def _record_uncommitted_task(self, task_id: str, task_path: Path, task_rel: str) -> None:
        """Commit the body of a task HEAD never saw, before the closing commit removes it.

        The record commit carries ``Closeout-Mode: record`` so the closing commit does
        not fold itself into it through the same-Task-Id amend.
        """
        if self._in_head(task_rel):
            return
        message = f"desk: registra {task_path.stem}\n\nTask-Id: {task_id}\nCloseout-Mode: record\n"
        added = self._run_git(["git", "add", "--", task_rel])
        if added.returncode != 0:
            raise ClosureCommitError(added.stderr.strip() or added.stdout.strip() or f"git add failed for {task_rel}")
        result = self._run_git(["git", "commit", "-m", message, "--", task_rel])
        if result.returncode != 0:
            raise ClosureCommitError(result.stderr.strip() or result.stdout.strip())

    def _git_ignores(self, path: str) -> bool:
        """Whether `path` is excluded by the project's ignore rules (a tracked file never is)."""
        result = self._run_git(["git", "check-ignore", "-q", "--", path])
        return result.returncode == 0

    def _unknown_registered_run_docs(self) -> list[str]:
        """run.md paths .sldb/store.yaml registers as RunDocs that exist on disk but
        git knows neither in the index nor in HEAD. A registered path without a file
        on disk is not the close's concern and is skipped.

        Git is asked three times in all, not per path: what the index and HEAD list, and
        which of the candidates the ignore rules exclude (``check-ignore --stdin``)."""
        from sldb.api import DeclaredStore

        try:
            includes = DeclaredStore.at(self.root / ".sldb").load_declaration().include
        except Exception:  # noqa: BLE001 - sin declaración legible no hay candidatos que preguntar a git
            return []
        candidates: list[str] = []
        for item in includes or []:
            if not isinstance(item, dict) or item.get("model") != "RunDoc":
                continue
            for entry in item.get("paths") or []:
                rel = entry.get("path") if isinstance(entry, dict) else entry
                if not isinstance(rel, str) or not rel or rel in candidates:
                    continue
                path = self.root / rel
                if path.is_file() and self._is_under(path.resolve(), self.root):
                    candidates.append(rel)
        if not candidates:
            return []
        known = set(self._git_text("ls-files", "-z", check=False).split("\0"))
        known |= set(self._git_text("ls-tree", "-r", "--name-only", "-z", "HEAD", check=False).split("\0"))
        unknown = [rel for rel in candidates if rel not in known]
        ignored = self._git_ignored(unknown)
        return [rel for rel in unknown if rel not in ignored]

    def _git_ignored(self, paths: list[str]) -> set[str]:
        """Which of ``paths`` the project's ignore rules exclude, in one ``git check-ignore``."""
        if not paths:
            return set()
        result = self._run_git(["git", "check-ignore", "--stdin", "-z"], input="\0".join(paths) + "\0")
        return {path for path in result.stdout.split("\0") if path}

    def _git_knows(self, path: str) -> bool:
        """Whether `path` matches anything in the index or in HEAD."""
        for argv in (["ls-files", "--", path], ["ls-tree", "-r", "--name-only", "HEAD", "--", path]):
            listed = self._run_git(["git", "-c", "core.quotepath=false", *argv])
            if listed.returncode == 0 and listed.stdout.strip():
                return True
        return False

    def _closed_review_dirs(self, closing: set[str]) -> list[Path]:
        """``desk/reviews/<task>`` folders of tasks already closed by an earlier commit: the task
        has a ``closeout: <task>`` commit and its document is gone from the desk. The receipts of
        the tasks this close closes stay: its own closing commit keeps them in git."""
        reviews = self.desk_root / "reviews"
        if not reviews.is_dir():
            return []
        subjects = self._git_text("log", "--format=%s", "--grep=^closeout: ", check=False).splitlines()
        closed = {line.split("closeout: ", 1)[1].split()[0] for line in subjects if line.startswith("closeout: ")}
        return [
            folder
            for folder in sorted(reviews.iterdir())
            if folder.is_dir()
            and folder.name in closed
            and folder.name not in closing
            and not (self.desk_root / "tasks" / f"{folder.name}.md").exists()
            and not (self.desk_root / "drawer" / "tasks" / f"{folder.name}.md").exists()
        ]

    def _untrack_closed_reviews(self, closing: set[str]) -> list[Path]:
        """Untrack (inside the close's transaction) the receipts of tasks closed before this close."""
        folders = self._closed_review_dirs(closing)
        for folder in folders:
            for path in sorted(folder.glob("*.md")):
                doc_access.untrack_doc(self.root, path)
        return folders

    def _remove_reviews(self, folders: list[Path], add_commit_path: Any) -> None:
        """Delete those receipt folders and stage what git tracked there (JP 2026-12-13: a closed
        task's receipts leave the desk; git keeps them at its closing commit)."""
        for folder in folders:
            rel = self._relative(folder)
            tracked = self._git_text("ls-files", "--", rel, check=False)
            if tracked:
                self._git_text("rm", "-r", "-q", "-f", "--ignore-unmatch", "--", rel, check=False)
                add_commit_path(rel)
            shutil.rmtree(folder, ignore_errors=True)

    def _run_git(self, argv: list[str], *, input: str | None = None) -> ProcessResult:
        """Run one git argv through the injected process runner (layer R1); core spawns no process."""
        if self._runner is None:
            raise RuntimeError(
                "ClosureService needs a ProcessRunner (from deskops.runtime.process_runner, "
                "injected by deskops.operations) to run git."
            )
        return self._runner.run(argv, cwd=self.root, input=input)

    def _git_text(self, *argv: str, check: bool = True) -> str:
        """stdout limpio del git del runner inyectado (core no spawna procesos: capa R1)."""
        result = self._run_git(["git", "-c", "core.quotepath=false", *argv])
        if check and result.returncode != 0:
            raise ClosureCommitError(f"git {' '.join(argv)} failed: {result.stderr.strip()}")
        return result.stdout.strip()
