"""``deskops retire`` handler: retire one obsolete desk document that has no dedicated verb."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deskops.operations import DeskopsOperations


class RetireCLI:
    """Retire one obsolete desk document that has no dedicated verb."""

    def run(self, args: Any) -> int:
        result = DeskopsOperations(Path(args.root)).retire_document(
            args.path,
            args.reason,
            list(args.ref or []),
            force=args.force,
        )
        print(f"Retired {result.path}")
        print(f"Reason: {result.reason}")
        print(f"Refs: {', '.join(result.refs)}")
        for board in result.boards:
            print(f"Unrouted from {board}")
        return 0
