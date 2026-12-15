"""La skill ``deskops-workflow`` no puede nombrar comandos ni flags inexistentes.

La referencia (``references/deskops-cli.md``) la genera ``deskops skill build``
desde el parser del CLI y ``MCP_SURFACE``; el resto de la skill (``SKILL.md`` y
las otras referencias) es prosa escrita, pero cada ``deskops ...`` que nombra
en bloques de código o en backticks tiene que existir en el parser, con sus
``--flags``. Un placeholder (``<kind>``, ``{a,b}``, ``...``) vale por el
subcomando que ocupa, pero el grupo previo tiene que existir y, en las
expansiones ``{...}``, cada alternativa tiene que ser un hijo real del grupo.
"""

from __future__ import annotations

import re
from pathlib import Path

from deskops.surfaces.cli.main import build_parser, main
from deskops.surfaces.skill import cli_reference_path, render_cli_reference

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / ".claude" / "skills" / "deskops-workflow"


def _parser_tree() -> dict[tuple[str, ...], object]:
    """path -> parser de cada nodo del árbol argparse (raíz incluida)."""
    tree: dict[tuple[str, ...], object] = {}

    def walk(parser, path: tuple[str, ...]) -> None:
        tree[path] = parser
        for action in parser._actions:
            choices = getattr(action, "choices", None)
            if isinstance(choices, dict):
                for name, subparser in choices.items():
                    walk(subparser, (*path, name))

    walk(build_parser(), ())
    return tree


def _children(tree: dict[tuple[str, ...], object], path: tuple[str, ...]) -> set[str]:
    return {name for candidate in tree if candidate[:-1] == path for name in candidate[-1:]}


def _flags_of(parser: object) -> set[str]:
    return {option for action in parser._actions for option in action.option_strings}  # type: ignore[attr-defined]


def _allowed_flags(tree: dict[tuple[str, ...], object], path: tuple[str, ...], *, wildcard: bool) -> set[str]:
    """Flags de la ruta resuelta; con placeholder, los de todo el subárbol del grupo."""
    prefixes = [path[:i] for i in range(len(path) + 1)]
    if not wildcard:
        return set().union(*(_flags_of(tree[prefix]) for prefix in prefixes))
    descendants = [candidate for candidate in tree if candidate[: len(path)] == path]
    return set().union(*(_flags_of(tree[candidate]) for candidate in descendants))


def _segments(text: str) -> list[str]:
    """Bloques de código y spans entre backticks de un Markdown."""
    fenced = re.findall(r"```[^\n]*\n(.*?)```", text, flags=re.S)
    prose = re.sub(r"```[^\n]*\n(.*?)```", "", text, flags=re.S)
    return [*fenced, *re.findall(r"`([^`\n]+)`", prose)]


def _occurrences(text: str) -> list[str]:
    """Cada invocación ``deskops ...`` nombrada en código o backticks."""
    found: list[str] = []
    for segment in _segments(text):
        for tail in re.findall(r"\bdeskops\b([^\n;]*)", segment):
            for piece in re.split(r"\s+then\s+", tail):
                if piece.strip():
                    found.append(f"deskops{piece}".strip())
    return found


def _is_placeholder(token: str) -> bool:
    return token.startswith(("<", "{")) or token in {"...", ".."}


def _resolve(tree, tokens: list[str]) -> tuple[tuple[str, ...], bool, list[str]]:
    """Camina el árbol siguiendo subcomandos; devuelve (ruta, placeholder, errores)."""
    path: tuple[str, ...] = ()
    errors: list[str] = []
    for token in tokens:
        if token.startswith("-"):
            break
        if token.startswith("{"):
            alternatives = [part.strip("} ") for part in token[1:].split(",") if part.strip("} ")]
            errors += [alt for alt in alternatives if alt not in _children(tree, path)]
            return path, True, errors
        if _is_placeholder(token):
            return path, True, errors
        if token in _children(tree, path):
            path = (*path, token)
            continue
        if _children(tree, path):
            errors.append(token)  # palabra que debería ser subcomando y no existe
        break
    return path, False, errors


def _check_occurrence(tree, occurrence: str) -> list[str]:
    """Errores de una invocación: ruta inexistente o flags que ese subcomando no tiene."""
    tokens = re.findall(r'"[^"]*"|\'[^\']*\'|\S+', occurrence)[1:]
    path, wildcard, errors = _resolve(tree, tokens)
    problems = [f"{occurrence!r}: subcomando inexistente bajo {' '.join(path) or 'deskops'}: {bad}" for bad in errors]
    named = {token.split("=")[0] for token in tokens if token.startswith("--")}
    named |= {token for token in tokens if re.fullmatch(r"-[A-Za-z]", token)}
    unknown = named - _allowed_flags(tree, path, wildcard=wildcard)
    problems += [f"{occurrence!r}: flag inexistente en deskops {' '.join(path)}: {flag}" for flag in sorted(unknown)]
    return problems


def test_skill_mentions_only_existing_commands_and_flags() -> None:
    """Todo `deskops ...` en backticks/código de la skill existe en el parser."""
    tree = _parser_tree()
    files = [SKILL_DIR / "SKILL.md", *sorted((SKILL_DIR / "references").glob("*.md"))]
    problems: list[str] = []
    total = 0
    for file in files:
        for occurrence in _occurrences(file.read_text(encoding="utf-8")):
            total += 1
            problems += [f"{file.relative_to(ROOT)}: {problem}" for problem in _check_occurrence(tree, occurrence)]
    assert total > 20, "el test no encontró menciones: se habría vuelto vacuo"
    assert problems == [], "\n".join(problems)


def test_cli_reference_matches_what_skill_build_generates(tmp_path: Path) -> None:
    """La referencia commiteada es byte a byte lo que genera `deskops skill build`."""
    committed = cli_reference_path(ROOT).read_text(encoding="utf-8")
    assert committed == render_cli_reference()
    assert main(["skill", "build", "--root", str(tmp_path)]) == 0
    generated = cli_reference_path(tmp_path).read_text(encoding="utf-8")
    assert generated == committed
