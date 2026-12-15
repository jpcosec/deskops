"""La referencia CLI de la skill ``deskops-workflow``, generada del parser.

``references/deskops-cli.md`` de la skill no se escribe a mano: cada fila sale
del árbol de ``build_parser()`` (comando, descripción de una línea y flags) y
de ``MCP_SURFACE`` (la herramienta MCP de los comandos de uso diario, o el
motivo de administración). ``deskops skill build`` regenera el archivo;
``tests/surfaces/test_skill_commands.py`` hace fallar la suite si el archivo
commiteado no es exactamente lo que este módulo genera.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from deskops.surfaces.cli.parser import build_parser
from deskops.surfaces.cli.registry import command_registry
from deskops.surfaces.mcp_surface import MCP_SURFACE

SKILL_DIR = Path(".claude") / "skills" / "deskops-workflow"
CLI_REFERENCE = SKILL_DIR / "references" / "deskops-cli.md"

_HEADER = """# deskops CLI reference

<!-- Generado por `deskops skill build` desde el parser del CLI y MCP_SURFACE. No editar a mano. -->

Cada fila es un comando del parser (`deskops <comando> --help` muestra el detalle y los flags completos):
descripción de una línea, flags del subcomando y, para los de uso diario, la herramienta MCP equivalente.
Los marcados como administración quedan fuera del MCP (ver el motivo en `MCP_SURFACE`).

| Comando | Descripción | Flags principales | MCP |
|---|---|---|---|
"""


def _parser_tree(parser: argparse.ArgumentParser, path: tuple[str, ...] = ()):
    """``(ruta, parser)`` de cada nodo del árbol argparse, en orden de declaración."""
    yield path, parser
    for action in parser._actions:
        choices = getattr(action, "choices", None)
        if isinstance(choices, dict):
            for name, subparser in choices.items():
                yield from _parser_tree(subparser, (*path, name))


def _flags(parser: argparse.ArgumentParser) -> list[str]:
    """Las opciones (strings) del subcomando, sin ``-h/--help``, en orden y sin repetir."""
    flags: list[str] = []
    for action in parser._actions:
        for option in action.option_strings:
            if option not in ("-h", "--help") and option not in flags:
                flags.append(option)
    return flags


def _cell(text: str) -> str:
    """Texto de una celda de tabla: una línea, sin backticks ni pipes que rompan la tabla."""
    return " ".join(text.split()).replace("`", "").replace("|", "\\|")


def _mcp_cell(command: str) -> str:
    tools, reason = MCP_SURFACE.get(command, ((), ""))
    if tools:
        return ", ".join(f"`{tool}`" for tool in tools)
    if reason:
        return f"— administración: {_cell(reason)}"
    return "— grupo: requiere un subcomando"


def render_cli_reference() -> str:
    """La referencia completa de comandos, lista para escribir a disco."""
    helps = {command.path: command.help for command in command_registry()}
    lines = [_HEADER]
    for path, parser in _parser_tree(build_parser()):
        if not path:
            continue
        command = " ".join(path)
        description = _cell(helps.get(path) or (parser.description or command).splitlines()[0])
        flags = " ".join(f"`{flag}`" for flag in _flags(parser)) or "—"
        lines.append(f"| `deskops {command}` | {description} | {flags} | {_mcp_cell(command)} |")
    lines.append("")
    lines.append("Regenerar tras cambiar el CLI: `deskops skill build --root .` (corre sobre este repo).")
    lines.append("")
    return "\n".join(lines)


def cli_reference_path(root: Path) -> Path:
    """Dónde vive la referencia generada dentro de un repo."""
    return Path(root) / CLI_REFERENCE


def build_cli_reference(root: Path) -> Path:
    """Escribe ``references/deskops-cli.md`` de la skill bajo ``root`` y devuelve su ruta."""
    path = cli_reference_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_cli_reference(), encoding="utf-8")
    return path
