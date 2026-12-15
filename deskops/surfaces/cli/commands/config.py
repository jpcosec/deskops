"""``deskops config set`` handler: write one desk config value, local (``--local``) or shared (``--shared``)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deskops.core.errors import UsageError


class ConfigCLI:
    """`deskops config set (--local|--shared) <key> <value>`: write desk config, validated."""

    def run(self, args: Any) -> int:
        if getattr(args, "config_command", None) != "set":
            raise UsageError(f"Unknown config command: {getattr(args, 'config_command', None)}")
        local, shared = getattr(args, "local", False), getattr(args, "shared", False)
        if local and shared:
            raise UsageError("deskops config set: pass only one of --local and --shared")
        if not local and not shared:
            raise UsageError(
                "deskops config set needs --local (desk/config.local.json, not versioned: machine paths "
                "and credentials belong there) or --shared (the versioned desk/config.json, for what is "
                "the same on every machine, e.g. closeout_test_patterns)"
            )
        from deskops.core.config import set_config_value

        print(set_config_value(Path(args.root).resolve(), args.key, args.value, shared=shared))
        return 0
