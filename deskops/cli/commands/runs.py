"""`deskops runs`: register runs launched outside dispatch and list the run index."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deskops.cli.render import render
from deskops.services.runs import RUN_INDEX
from deskops.services.runs import list_runs
from deskops.services.runs import register_run


def _format_run(entry: dict[str, Any]) -> str:
    return (
        f"{entry.get('task_id')} | {entry.get('run_id')} | host: {entry.get('host') or '-'} "
        f"| mode: {entry.get('mode') or '-'} | outcome: {entry.get('outcome') or '-'} "
        f"| {entry.get('run_dir')}"
    )


class RunsCLI:
    """Register an external run in the index, or list the index of this checkout."""

    def run(self, args: Any) -> int:
        root = Path(args.root).resolve()
        fmt = getattr(args, "format", "text")
        if args.runs_command == "register":
            entry = register_run(
                root,
                task_id=args.task,
                run_dir=getattr(args, "run_dir", None),
                run_id=getattr(args, "run_id", None),
                mode=getattr(args, "mode", None) or "external",
                host=getattr(args, "host", None),
                outcome=getattr(args, "outcome", None) or "in_progress",
                started_at=getattr(args, "started_at", None),
            )

            def _text(registered: dict[str, Any]) -> str:
                run = registered["run"]
                return (
                    f"Registered run {run['run_id']} for {run['task_id']} in {run['run_dir']} "
                    f"(host: {run['host']}, mode: {run['mode']}, outcome: {run['outcome']})\n"
                    f"Index: {root / RUN_INDEX}"
                )

            return render({"run": entry}, fmt, _text)
        if args.runs_command == "list":
            runs = list_runs(root, task_id=getattr(args, "task", None), host=getattr(args, "host", None))
            return render(
                {"runs": runs, "runs_total": len(runs)},
                fmt,
                lambda data: "\n".join(_format_run(run) for run in data["runs"]) or "No runs in the index.",
            )
        return 1
