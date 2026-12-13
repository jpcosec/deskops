"""``deskops queue`` handler: add, run, list jobs and set job fields.

The queue itself lives in ``deskops.runtime.queue`` (reached through the operations
facade); this surface renders its output and injects the failure notifier, which
leaves an inbox note through ``deskops message send`` (layer R6).
"""

from __future__ import annotations

import contextlib
import io
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from deskops.core.errors import UsageError
from deskops.operations import DeskopsOperations
from deskops.surfaces.cli.commands.message import MessageCLI
from deskops.surfaces.cli.render import render


def _notify_failure(root: Path, job: dict[str, Any], interrupted: bool) -> None:
    """Leave an inbox note with the function behind `deskops message send`."""
    if interrupted:
        body = f"Trabajo {job['id']} interrumpido. Tipo: {job['kind']}. Tarea: {job['task_id']}."
    else:
        code = "timeout" if job.get("timeout") else job.get("exit_code")
        body = f"Tipo: {job['kind']}. Tarea: {job['task_id']}. Codigo de salida: {code}. Log: {job.get('log')}"
    args = SimpleNamespace(
        title=f"queue: {job['id']}",
        message=body,
        kind="unclear",
        root=str(root),
        desk_root=None,
        repo=None,
        store=None,
        pythonpath=None,
        sender=None,
        format="json",
    )
    cwd = os.getcwd()
    try:
        os.chdir(root)
        with contextlib.redirect_stdout(io.StringIO()):
            MessageCLI()._deliver_note(args)
    except Exception as exc:  # the job already failed; a lost note must not hide that
        print(f"Warning: could not leave the inbox note for {job['id']}: {exc}", file=sys.stderr)
    finally:
        os.chdir(cwd)


class QueueCLI:
    """`deskops queue {add|run|list|job set}`; the subcommand is required."""

    def run(self, args: Any) -> int:
        root = Path(args.root).resolve()
        operations = DeskopsOperations(root)
        cmd = args.queue_command
        if cmd == "add":
            job_id = operations.queue_add(args.kind, args.task, args.transition)
            if job_id is not None:  # None: nothing enqueued, and enqueue already said why
                print(job_id)
            return 0
        if cmd == "run":
            return operations.queue_run(bool(args.all), notify_failure=_notify_failure)
        if cmd == "job" and args.queue_job_command == "set":
            print(operations.queue_set_job_field(args.job, args.field, args.value))
            return 0
        if cmd == "list":
            return render(operations.queue_list(), args.format, _format_list)
        raise UsageError(f"Unknown queue command: {cmd}")


def _format_list(data: dict[str, list[dict[str, Any]]]) -> str:
    lines: list[str] = []
    for state in ("pending", "running", "done", "failed"):
        lines.append(f"{state} ({len(data[state])})")
        for job in data[state]:
            extra = ""
            if state in ("done", "failed"):
                extra = " | timeout" if job.get("timeout") else f" | exit {job.get('exit_code')}"
            lines.append(f"  {job['id']} | {job['kind']} | {job['task_id']}{extra}")
    return "\n".join(lines)
