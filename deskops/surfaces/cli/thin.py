"""deskops' entry point: a thin client that hands the command to the store's resident.

Only the standard library and `sldb.resident.client` (itself standard library only) are
imported here, so a command the resident runs never pays for importing deskops, sldb or
pydantic. Without a resident (`SLDB_NO_RESIDENT=1`, no store at the context root, the first
command after the code changed, an sldb without residents) the command runs in process,
exactly as before. Commands that run long or set a desk up run in process always.
"""

from __future__ import annotations

import os
import sys

#: Commands that set a store up or run for minutes: a resident runs one command at a time,
#: and these would hold every other command of the desk behind them.
IN_PROCESS = frozenset({"init", "bootstrap", "runtime", "queue", "dispatch", "integrate", "review", "test"})

ENTRY = "deskops.surfaces.cli.main:main"
HOOKS = "deskops.surfaces.cli.resident"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    code = _forward(args) if argv is None else None
    if code is not None:
        return code
    from deskops.surfaces.cli.main import main as run

    return run(argv)


def _forward(args: list[str]) -> int | None:
    command = next((token for token in args if not token.startswith("-")), None)
    if command in IN_PROCESS:
        return None
    try:
        from sldb.resident import client
        from sldb.resident.roots import option_value, store_root
    except ImportError:
        return None
    # This module lives in ``deskops/surfaces/cli/``; the package dir is three levels up.
    package = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sldb_package = os.path.dirname(os.path.dirname(os.path.abspath(client.__file__)))
    root = store_root(os.getcwd(), option_value(args, "--root"))
    return client.forward("deskops", ENTRY, args, root, [package, sldb_package], hooks=HOOKS)
