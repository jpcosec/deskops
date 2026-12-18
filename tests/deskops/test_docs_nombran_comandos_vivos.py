"""Los documentos y la skill nombran solo comandos de deskops que existen."""

from __future__ import annotations

import re
from pathlib import Path

from deskops.operations import interface
from deskops.surfaces.cli import _declared, cli_words

REPO = Path(__file__).resolve().parents[2]
SCOPE = [
    REPO / "README.md",
    *sorted((REPO / "docs").glob("*.md")),
    REPO / ".claude/skills/deskops-workflow/SKILL.md",
    *sorted((REPO / ".claude/skills/deskops-workflow/references").glob("*.md")),
]
_CODE = re.compile(r"```.*?```|`[^`\n]+`", re.S)
_COMMAND = re.compile(r"(?<![\w./-])deskops\s+([a-z][a-z-]*)(?:[ \t]+([a-z][a-z-]*))?")


def _commands() -> dict[str, set[str]]:
    """Top-level command -> its subcommands (empty for a single-word command)."""
    words: dict[str, set[str]] = {}
    for name in interface.__all__:
        fn = getattr(interface, name)
        if "cli" in _declared(fn).get("surfaces", ("cli", "mcp")):
            parts = cli_words(fn)
            words.setdefault(parts[0], set())
            if len(parts) > 1:
                words[parts[0]].add("-".join(parts[1:]))
    return words


def test_docs_name_only_live_commands() -> None:
    live = _commands()
    dead = []
    for path in SCOPE:
        for span in _CODE.findall(path.read_text(encoding="utf-8")):
            for word, sub in _COMMAND.findall(span):
                if word not in live:
                    dead.append(f"{path.relative_to(REPO)}: deskops {word}")
                elif live[word] and sub and sub not in live[word]:
                    dead.append(f"{path.relative_to(REPO)}: deskops {word} {sub}")
    assert not dead, "\n".join(sorted(set(dead)))
