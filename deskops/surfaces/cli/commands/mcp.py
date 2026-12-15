"""``deskops mcp install``: registra el servidor MCP de deskops en un cliente, por stdio.

El comando registrado es siempre el stdio de sldb con esta extensión
(``python -m sldb mcp --store <repo>/.sldb --extension deskops.surfaces.mcp_extension:register``):
nada de `fastmcp install`, que escribe una entrada HTTP sin `--transport stdio`
(ver docs/mcp-fastmcp.md). Con ``--dry-run`` se imprime el comando sin ejecutarlo.
"""

from __future__ import annotations

import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

EXTENSION = "deskops.surfaces.mcp_extension:register"
SERVER_NAME = "deskops"


def server_argv(root: Path, python: str | None = None) -> list[str]:
    """El comando stdio del servidor: sldb mcp con la extensión de deskops."""
    return [
        python or sys.executable,
        "-m",
        "sldb",
        "mcp",
        "--store",
        str(Path(root).resolve() / ".sldb"),
        "--extension",
        EXTENSION,
    ]


def install_argv(
    root: Path, *, client: str = "claude-code", scope: str = "project", python: str | None = None
) -> list[str]:
    """El comando que registra el servidor en el cliente (claude-code vía `claude mcp add`)."""
    if client != "claude-code":
        raise ValueError(f"cliente MCP no soportado: {client} (solo claude-code)")
    return ["claude", "mcp", "add", "--scope", scope, SERVER_NAME, "--", *server_argv(root, python)]


class McpCLI:
    """`deskops mcp install [--client claude-code] [--scope project|user] [--dry-run]`."""

    def run(self, args: Any) -> int:
        if getattr(args, "mcp_command", None) != "install":
            print("Usage: deskops mcp install [--client claude-code] [--scope project|user] [--dry-run]")
            return 1
        root = Path(getattr(args, "root", ".")).resolve()
        argv = install_argv(
            root, client=getattr(args, "client", None) or "claude-code", scope=getattr(args, "scope", None) or "project"
        )
        if getattr(args, "dry_run", False):
            print(shlex.join(argv))
            return 0
        try:
            # cwd=root: con --scope project, claude escribe .mcp.json en el directorio actual, y debe
            # quedar en el repo del desk, no donde se corrió el comando.
            completed = subprocess.run(argv, check=False, cwd=root)  # noqa: S603 - argv construido acá, sin shell
        except FileNotFoundError:
            print("Error: no se encontró `claude` en PATH; instalá Claude Code o usá --dry-run para ver el comando.")
            return 1
        return completed.returncode
