"""Los docs son materializaciones de átomos y no nombran comandos inexistentes.

Cada sección (``##``/``###``/``####``) de los seis documentos materializados
cita al menos un átomo existente —una línea ``Átomo: <id>`` o un enlace a
``desk/atoms/<id>.md`` fuera de los bloques de código— y cada
``deskops <cmd> <sub>`` en un bloque de código existe en el parser
(``deskops.surfaces.cli.main.build_parser``, el mismo que imprime
``deskops --help``).

Las secciones dentro de bloques de código (los ``##`` de un ejemplo de issue
en el manual, por ejemplo) no son secciones del documento y se ignoran, igual
que el frontmatter YAML.
"""

from __future__ import annotations

import re
import shlex
from pathlib import Path

import pytest

from deskops.surfaces.cli.main import build_parser

REPO_ROOT = Path(__file__).resolve().parents[2]
ATOMS_DIR = REPO_ROOT / "desk" / "atoms"
DOCS = [
    REPO_ROOT / "README.md",
    REPO_ROOT / "docs" / "quickstart.md",
    REPO_ROOT / "docs" / "faq.md",
    REPO_ROOT / "docs" / "workflow-policy-reference.md",
    REPO_ROOT / "docs" / "operator-manual.md",
    REPO_ROOT / "docs" / "capas.md",
]

HEADING = re.compile(r"^(#{2,4})\s+(\S.*)$")
ATOM_LINE = re.compile(r"Átomo:\s*`?([A-Za-z0-9\-áéíóú]+)`?")
ATOM_LINK = re.compile(r"desk/atoms/([A-Za-z0-9\-áéíóú]+)\.md")


def _atom_ids() -> set[str]:
    return {path.stem for path in ATOMS_DIR.rglob("*.md")}


def _sections(lines: list[str]) -> list[tuple[str, list[str]]]:
    """``(heading, body lines until the next heading of any level)`` outside fences/frontmatter."""
    sections: list[tuple[str, list[str]]] = []
    current: tuple[str, list[str]] | None = None
    in_frontmatter = bool(lines) and lines[0].strip() == "---"
    in_fence = False
    for line in lines:
        if in_frontmatter:
            if line.strip() == "---":
                in_frontmatter = False
            continue
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = HEADING.match(line)
        if match:
            current = (f"{match.group(1)} {match.group(2).strip()}", [])
            sections.append(current)
            continue
        if current is not None:
            current[1].append(line)
    return sections


def _cited_atoms(section_lines: list[str]) -> list[str]:
    cited: list[str] = []
    for line in section_lines:
        cited += ATOM_LINE.findall(line)
        cited += ATOM_LINK.findall(line)
    return cited


@pytest.mark.parametrize("doc", DOCS, ids=[doc.name for doc in DOCS])
def test_each_section_cites_an_existing_atom(doc: Path) -> None:
    assert doc.is_file(), f"missing materialized doc: {doc}"
    atoms = _atom_ids()
    for heading, body in _sections(doc.read_text(encoding="utf-8").splitlines()):
        cited = _cited_atoms(body)
        assert cited, f"{doc.relative_to(REPO_ROOT)}: section {heading!r} cites no atom"
        unknown = [atom for atom in cited if atom not in atoms]
        assert not unknown, (
            f"{doc.relative_to(REPO_ROOT)}: section {heading!r} cites atoms that do not exist: {unknown}"
        )


def _subparsers(parser) -> dict:
    for action in parser._actions:
        choices = getattr(action, "choices", None)
        if isinstance(choices, dict) and choices and hasattr(action, "_name_parser_map"):
            return choices
    return {}


def _command_violations(doc: Path) -> list[str]:
    parser = build_parser()
    top = _subparsers(parser)
    violations: list[str] = []
    for block in re.findall(r"```[^\n]*\n(.*?)```", doc.read_text(encoding="utf-8"), re.DOTALL):
        joined = re.sub(r"\\\n\s*", " ", block)
        for raw_line in joined.splitlines():
            try:
                tokens = shlex.split(raw_line)
            except ValueError:
                continue
            for index, token in enumerate(tokens):
                if token != "deskops" and not token.endswith("$(deskops"):
                    continue
                # Only a `deskops` in command position counts: at the start of
                # the line, after `$(`, `;`, `&&`, `|` or a `:` ("Fix:
                # deskops ..."), or after `-m` (`python -m deskops ...`).
                # The word in prose ("differs from the deskops package") does not.
                previous = tokens[index - 1] if index else ""
                if not (
                    index == 0
                    or previous in {"-m", ";", "&&", "|", "then", "else", "do", "exec"}
                    or previous.endswith(("$(", ":"))
                    or token.endswith("$(deskops")
                ):
                    continue
                rest = tokens[index + 1 :]
                if not rest or rest[0].startswith("-") or "<" in rest[0]:
                    continue
                if rest[0] not in top:
                    violations.append(f"{doc.name}: deskops {rest[0]} :: {raw_line.strip()}")
                    continue
                current = top[rest[0]]
                cursor = 1
                while cursor < len(rest) and not rest[cursor].startswith("-") and "<" not in rest[cursor]:
                    subs = _subparsers(current)
                    if rest[cursor] in subs:
                        current = subs[rest[cursor]]
                        cursor += 1
                        continue
                    if subs:
                        violations.append(
                            f"{doc.name}: deskops {' '.join(rest[: cursor + 1])} is not a subcommand "
                            f"of deskops {' '.join(rest[:cursor])} :: {raw_line.strip()}"
                        )
                    break
    return violations


@pytest.mark.parametrize("doc", DOCS, ids=[doc.name for doc in DOCS])
def test_code_blocks_only_name_existing_deskops_commands(doc: Path) -> None:
    violations = _command_violations(doc)
    assert not violations, "commands in code blocks that the parser does not have:\n" + "\n".join(violations)
