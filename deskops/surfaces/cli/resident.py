"""deskops' hooks for its resident (`python -m sldb.resident.start ... --hooks deskops.surfaces.cli.resident`).

`warm` loads, once, the CLI, its parser and every command handler module, so no command pays an
import. `before_command` drops what deskops keeps for one command only: the source hash each
document had when this command read it (`doc_access._READ_HASHES`, the guard of its next update),
which a later command must take from the store again, as a new process would.
"""

from __future__ import annotations

import importlib


def warm() -> None:
    from deskops.surfaces.cli.main import _parser
    from deskops.surfaces.cli.registry import command_registry

    _parser()
    for module in sorted({command.handler.partition(":")[0] for command in command_registry() if command.handler}):
        try:
            importlib.import_module(module)
        except Exception:  # a handler whose optional dependency is missing fails when it runs
            pass


def before_command() -> None:
    from deskops.operations import doc_access

    doc_access._READ_HASHES.clear()
