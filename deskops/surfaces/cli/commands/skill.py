"""``deskops skill build``: regenera la referencia CLI de la skill desde el parser."""

from __future__ import annotations

from pathlib import Path
from typing import Any


class SkillCLI:
    """`deskops skill build [--root <repo>]` escribe references/deskops-cli.md de la skill."""

    def run(self, args: Any) -> int:
        if getattr(args, "skill_command", None) != "build":
            print("Usage: deskops skill build [--root <repo>]")
            return 1
        from deskops.surfaces.skill import build_cli_reference

        path = build_cli_reference(Path(getattr(args, "root", ".") or "."))
        print(f"Wrote {path}")
        return 0
