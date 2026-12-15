"""Contrato CLI↔MCP: la superficie no se puede separar de los comandos.

Todo comando hoja del CLI está clasificado en ``MCP_SURFACE`` (diario con
herramienta, o administración con motivo); toda herramienta diaria está
registrada por la extensión; y toda herramienta registrada (fuera de las
dos de sonda) corresponde a un comando diario. Un comando nuevo en el CLI
sin clasificar hace fallar este test.

La instalación (`deskops mcp install`) se prueba con `--dry-run` y con un
`claude` falso en PATH: nunca contra el Claude Code real de la máquina.
"""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import deskops.surfaces.mcp_extension as mcp_extension
from deskops.surfaces.cli.main import main
from deskops.surfaces.cli.registry import command_registry
from deskops.surfaces.mcp_surface import MCP_PROBE_TOOLS, MCP_SURFACE, admin_commands, daily_tools


@dataclass
class FakeServer:
    def __init__(self) -> None:
        self.tools: dict[str, Any] = {}

    def tool(self):
        def decorator(fn):
            self.tools[fn.__name__] = fn
            return fn

        return decorator


@dataclass
class FakeContext:
    project_root: Path
    store_path: Path
    level: int = 0
    actor: str = "agent:test"


def registered_tools(tmp_path: Path) -> set[str]:
    server = FakeServer()
    context = FakeContext(project_root=tmp_path, store_path=tmp_path / ".sldb")
    mcp_extension.register(server, context)
    return set(server.tools)


def leaf_commands() -> set[str]:
    return {" ".join(command.path) for command in command_registry() if not command.subcommand_dest}


def test_every_cli_leaf_command_is_classified() -> None:
    """Un comando hoja nuevo sin clasificar (o una clasificación huérfana) falla acá."""
    assert set(MCP_SURFACE) == leaf_commands()


def test_admin_commands_carry_a_reason_and_no_tool() -> None:
    for command, reason in admin_commands().items():
        assert reason.strip(), f"{command}: comando (b) sin motivo"
        assert MCP_SURFACE[command][0] == ()


def test_daily_commands_carry_tools() -> None:
    for command, (tools, _reason) in MCP_SURFACE.items():
        if command not in admin_commands():
            assert tools, f"{command}: comando diario sin herramienta"


def test_every_daily_tool_is_registered_and_nothing_extra(tmp_path: Path) -> None:
    registered = registered_tools(tmp_path)
    assert daily_tools() <= registered
    assert registered <= daily_tools() | set(MCP_PROBE_TOOLS)


def test_write_tools_are_registered_daily_tools(tmp_path: Path) -> None:
    registered = registered_tools(tmp_path)
    assert mcp_extension._WRITE_TOOLS <= registered
    assert mcp_extension._WRITE_TOOLS <= daily_tools()


def test_mcp_install_dry_run_prints_the_stdio_command(capsys, tmp_path: Path) -> None:
    result = main(["mcp", "install", "--root", str(tmp_path), "--scope", "user", "--dry-run"])

    out = capsys.readouterr().out
    assert result == 0
    assert out.startswith("claude mcp add --scope user deskops -- ")
    assert " -m sldb mcp " in out
    assert f"--store {tmp_path / '.sldb'}" in out
    assert "--extension deskops.surfaces.mcp_extension:register" in out


def test_mcp_install_runs_claude_from_path(capsys, tmp_path: Path, monkeypatch) -> None:
    """Con un `claude` falso en PATH: se ejecuta ese binario, nunca el real."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "claude-calls.json"
    fake = bin_dir / "claude"
    cwd_file = tmp_path / "claude-cwd.txt"
    fake.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$@\" > {calls}\npwd > {cwd_file}\nexit 0\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")

    result = main(["mcp", "install", "--root", str(tmp_path), "--dry-run", "--scope", "project"])
    # --dry-run no ejecuta nada aunque haya un claude en PATH.
    assert result == 0
    assert not calls.exists()

    result = main(["mcp", "install", "--root", str(tmp_path), "--scope", "project"])

    assert result == 0
    argv = calls.read_text().splitlines()
    assert argv[:2] == ["mcp", "add"] or argv[:3] == ["mcp", "add", "--scope"]
    assert "deskops" in argv
    assert "-m" in argv and "sldb" in argv and "mcp" in argv
    assert str(tmp_path / ".sldb") in argv
    assert "deskops.surfaces.mcp_extension:register" in argv
    # claude corre en el repo del desk: con --scope project su .mcp.json queda ahí.
    assert cwd_file.read_text().strip() == str(tmp_path.resolve())
