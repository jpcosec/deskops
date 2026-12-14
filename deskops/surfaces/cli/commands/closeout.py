"""``deskops closeout`` handler: verify a task's evidence and make its tool-made closing commit."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from deskops.operations import ClosureService, DeskopsOperations


def _task_root(args: Any) -> Path:
    """``--root``, or in pr mode the worktree of the task's ``task/<id>`` branch (said on stderr).

    The closeout of a pr-mode task travels inside its PR, so it is verified and committed on
    ``task/<id>``, in that branch's own worktree; the main checkout never changes branch.
    """
    from deskops.operations import pr_task_root

    root = Path(args.root).resolve()
    selector = str(getattr(args, "task", "") or "").strip()
    if not selector:
        return root
    candidates = [selector]
    try:
        from deskops.operations import doc_access

        resolved = doc_access.resolve_artifact_selector(root, "artifact.task", root / "desk" / "tasks", selector)
        candidates.insert(0, Path(resolved).stem)
    except Exception:  # noqa: BLE001 - an unresolved selector keeps --root; the service reports it
        pass
    for task_id in dict.fromkeys(candidates):
        task_root = pr_task_root(root, task_id)
        if task_root != root:
            print(f"modo pr: closeout en el worktree {task_root} (rama task/{task_id})", file=sys.stderr)
            return task_root
    return root


class CloseoutCLI:
    """Tool-made closing commits, linked to run evidence or marked manual.

        The closing commit is created by ``ClosureService``, not by agent
        discretion. With --run-dir the commit message carries immutable trailers
        linking it to the run evidence directory; with --no-run it carries
        Closeout-Mode: manual and the stated reason instead. ``supersede`` closes a
        task whose subject no longer exists, with a reason and a resolvable ref
        instead of run evidence; ``retire`` removes a task that was already resolved
        before the ritual lifecycle, keeping its status; ``resolved-by`` closes a task
    whose work already entered the history, with an ancestor commit and an accepted
    test instead of an atom per file. Either way an append-only
        index records the task
        and run, committed together with the closing commit; the commit hash is
        resolved from its Task-Id trailer.
    """

    def run(self, args: Any) -> int:
        command = getattr(args, "closeout_command", None)
        if command == "commit":
            return self._commit(args)
        if command == "supersede":
            return self._supersede(args)
        if command == "defer":
            return self._defer(args)
        if command == "retire":
            return self._retire(args)
        if command == "resolved-by":
            return self._resolved_by(args)
        if command == "verify":
            return self._verify(args)
        print("Usage: deskops closeout {commit|supersede|defer|retire|resolved-by|verify} ...")
        return 1

    def _retire(self, args: Any) -> int:
        root = Path(args.root).resolve()
        service = ClosureService(root, DeskopsOperations(root))
        outcome = service.close_retired(
            args.task,
            reason=getattr(args, "reason", "") or "",
            refs=getattr(args, "ref", None),
        )
        for message in outcome.messages:
            print(message)
        return outcome.exit_code

    def _resolved_by(self, args: Any) -> int:
        # --test is not required at parse time: a type with document evidence may
        # close citing a --validation command instead, and a type declaring neither
        # tests nor document evidence (e.g. task.aggregate) needs neither flag.
        # When the type does require one and neither flag is given, fail as a
        # missing argument (exit 2), as argparse did when --test was required.
        root = Path(args.root).resolve()
        service = ClosureService(root, DeskopsOperations(root))
        if (
            not getattr(args, "test", None)
            and not getattr(args, "validation", None)
            and getattr(args, "authorized_by", None) is None
            and service.resolved_by_requires_test_or_validation(args.task)
        ):
            print(
                "deskops closeout resolved-by: error: --test/--validation required "
                "(or, only with a human's explicit permission, --authorized-by <name>)",
                file=sys.stderr,
            )
            return 2
        outcome = service.close_resolved_by(
            args.task,
            reason=getattr(args, "reason", "") or "",
            refs=getattr(args, "ref", None),
            tests=getattr(args, "test", None),
            paths=getattr(args, "paths", None),
            message=getattr(args, "message", None),
            validations=getattr(args, "validation", None),
            authorized_by=getattr(args, "authorized_by", None),
        )
        for message in outcome.messages:
            print(message)
        return outcome.exit_code

    def _supersede(self, args: Any) -> int:
        root = Path(args.root).resolve()
        service = ClosureService(root, DeskopsOperations(root))
        tasks = args.task if isinstance(args.task, (list, tuple)) else [args.task]
        outcome = (
            service.close_superseded_many(
                list(tasks),
                reason=getattr(args, "reason", "") or "",
                refs=getattr(args, "ref", None),
            )
            if len(tasks) > 1
            else service.close_superseded(
                tasks[0] if tasks else "",
                reason=getattr(args, "reason", "") or "",
                refs=getattr(args, "ref", None),
            )
        )
        for message in outcome.messages:
            print(message)
        return outcome.exit_code

    def _defer(self, args: Any) -> int:
        root = _task_root(args)
        service = ClosureService(root, DeskopsOperations(root))
        outcome = service.defer_task(
            args.task,
            reason=getattr(args, "reason", "") or "",
            refs=getattr(args, "ref", None),
            paths=getattr(args, "paths", None),
            message=getattr(args, "message", None),
        )
        for message in outcome.messages:
            print(message)
        return outcome.exit_code

    def _verify(self, args: Any) -> int:
        root = _task_root(args)
        # verify also writes the evidence receipts (CC33a); the envelope is unchanged.
        report = DeskopsOperations(root).closure.verify_task_closeout(
            args.task, write_receipts=True, run_dir=getattr(args, "run_dir", None)
        )
        print(json.dumps(report, indent=2, sort_keys=True))
        # The JSON stays machine-readable on stdout; the declared/found line and the
        # alerts are always said aloud on stderr, never silently folded into the report.
        print(f"Closeout gate: {report['summary']}", file=sys.stderr)
        for alert in report.get("alerts") or []:
            print(f"ALERTA {alert['code']}: {alert['message']}", file=sys.stderr)
        return 0 if report["ok"] else 1

    def _commit(self, args: Any) -> int:
        run_dir_arg = getattr(args, "run_dir", None)
        no_run = bool(getattr(args, "no_run", False))
        reason = getattr(args, "reason", None)
        if run_dir_arg and no_run:
            print("Pass either --run-dir or --no-run, not both.")
            return 1
        if not run_dir_arg and not no_run:
            print(
                "Closing a task needs one of two routes: --run-dir <runs/subagents/dir> to link the "
                'commit to a subagent run, or --no-run --reason "<why>" to close it manually.'
            )
            return 1
        if no_run:
            return self._commit_manual(args, reason)
        if reason is not None:
            print("--reason applies only to --no-run; a --run-dir closeout takes its evidence from the run.")
            return 1
        return self._commit_with_run(args)

    def _commit_manual(self, args: Any, reason: str | None) -> int:
        root = _task_root(args)
        run_only = [
            flag for flag, attr in (("--run-id", "run_id"), ("--session", "session")) if getattr(args, attr, None)
        ]
        if run_only:
            print(f"{', '.join(run_only)} applies only to --run-dir; a --no-run closeout has no run to record.")
            return 1
        if not " ".join((reason or "").split()):
            print("--no-run needs a non-empty --reason saying why the task closes without a subagent run.")
            return 1

        service = ClosureService(root, DeskopsOperations(root))
        outcome = service.close_manual(
            args.task,
            reason=reason or "",
            paths=getattr(args, "paths", None),
            message=getattr(args, "message", None),
        )
        for message in outcome.messages:
            print(message)
        return outcome.exit_code

    def _commit_with_run(self, args: Any) -> int:
        root = _task_root(args)
        service = ClosureService(root, DeskopsOperations(root))
        outcome = service.close_with_run(
            args.task,
            run_dir=args.run_dir,
            paths=getattr(args, "paths", None),
            run_id=getattr(args, "run_id", None),
            session=getattr(args, "session", None),
            message=getattr(args, "message", None),
        )
        for message in outcome.messages:
            print(message)
        return outcome.exit_code
