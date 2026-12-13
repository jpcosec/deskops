"""``deskops config set --local`` handler: validate and write one machine-local desk config value."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deskops.core.errors import UsageError


class ConfigCLI:
    """`deskops config set --local <key> <value>`: write machine-local desk config, validated."""

    def run(self, args: Any) -> int:
        if getattr(args, "config_command", None) != "set":
            raise UsageError(f"Unknown config command: {getattr(args, 'config_command', None)}")
        if not getattr(args, "local", False):
            raise UsageError(
                "deskops config set only writes desk/config.local.json: pass --local "
                "(machine paths and credentials belong there, not in the versioned desk/config.json)"
            )
        from deskops.core.config import set_local_config_value

        print(set_local_config_value(Path(args.root).resolve(), args.key, args.value))
        return 0
