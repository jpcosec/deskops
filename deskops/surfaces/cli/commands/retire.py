"""``deskops retire`` handler: retire one obsolete desk document that has no dedicated verb."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deskops.core.retire import retire_document
from deskops.runtime.git_refs import GitRefChecker


class RetireCLI:
    """Retire one obsolete desk document that has no dedicated verb."""

    def run(self, args: Any) -> int:
        result = retire_document(
            Path(args.root),
            args.path,
            args.reason,
            list(args.ref or []),
            force=args.force,
            git_refs=GitRefChecker(),
        )
        print(f"Retired {result.path}")
        print(f"Reason: {result.reason}")
        print(f"Refs: {', '.join(result.refs)}")
        for board in result.boards:
            print(f"Unrouted from {board}")
        return 0
