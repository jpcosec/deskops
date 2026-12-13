"""``deskops dispatch`` handler: start and reap agent dispatches.

The launch itself lives in ``deskops.runtime.dispatch``; this surface reaches it
through the operations facade, which injects the prompt factory (layer D4).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deskops.core.errors import UsageError
from deskops.operations import DeskopsOperations


class DispatchCLI:
    """`deskops dispatch {start|reap}`; the subcommand is required."""

    def run(self, args: Any) -> int:
        root = Path(args.root).resolve()
        operations = DeskopsOperations(root)
        cmd = args.dispatch_command
        if cmd == "start":
            return operations.dispatch_start(
                args.agent_role, args.task, only_prompt=bool(getattr(args, "only_prompt", False))
            )
        if cmd == "reap":
            return operations.dispatch_reap(args.task)
        raise UsageError(f"Unknown dispatch command: {cmd}")
