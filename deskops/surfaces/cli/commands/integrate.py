"""``deskops integrate`` handler: graft a task branch (or a phase) onto the target branch.

The graft itself lives in ``deskops.runtime.integrate``; this surface reaches it
through the operations facade, which injects the ops graph check (layer D5).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from deskops.core.errors import UsageError
from deskops.operations import DeskopsOperations


class IntegrateCLI:
    """`deskops integrate --task <id> | --task-from-env | --phase <id> [--dry-run] [--root .]`."""

    def run(self, args: Any) -> int:
        root = Path(args.root).resolve()
        operations = DeskopsOperations(root)
        task = getattr(args, "task", None)
        from_env = bool(getattr(args, "task_from_env", False))
        phase = (getattr(args, "phase", None) or "").strip()
        if sum([bool(task and str(task).strip()), from_env, bool(phase)]) > 1:
            raise UsageError("--task, --task-from-env y --phase son excluyentes.")
        if phase:
            return operations.integrate_task("", bool(getattr(args, "dry_run", False)), phase_id=phase)
        if from_env:
            task = os.environ.get("DESKOPS_TASK_ID", "")
        task = (task or "").strip()
        if not task:
            raise UsageError(
                "integrate necesita --task <id>, --task-from-env con DESKOPS_TASK_ID no vacia o --phase <id>."
            )
        return operations.integrate_task(task, bool(getattr(args, "dry_run", False)))
