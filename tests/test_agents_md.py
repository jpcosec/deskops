"""Guard: AGENTS.md routes only to paths and owners that exist.

Task ``task-agents-md-sin-contradicciones``: every skill and repo AGENTS.md
names must exist, retired owners must not be presented as current, and the
three layers from the diagnostic must be named. Sibling checkouts
(``../sldb``, ``../specir``) are verified when present and skipped in a
standalone clone of this repo, where they cannot be resolved.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AGENTS = ROOT / "AGENTS.md"

# Disposable sandbox example in the working rules: created on demand, not a
# path the repo ships.
SANDBOX_PREFIX = ".tmp/"


def _named_paths() -> list[str]:
    paths: list[str] = []
    for token in re.findall(r"`([^`]+)`", AGENTS.read_text(encoding="utf-8")):
        token = token.strip()
        if ("/" in token or token.endswith(".md")) and " " not in token:
            paths.append(token)
    return paths


def test_every_path_named_in_agents_md_exists() -> None:
    missing: list[str] = []
    for token in _named_paths():
        if token.startswith(SANDBOX_PREFIX):
            continue
        if token.startswith("../"):
            sibling = ROOT / token
            top = ROOT.parent / token.split("/")[1]
            if not top.exists():
                continue  # standalone clone: sibling repos are not present
            if not sibling.exists():
                missing.append(token)
            continue
        if not (ROOT / token).exists():
            missing.append(token)
    assert missing == [], (
        "AGENTS.md names paths that do not exist in this repo: " + ", ".join(missing)
    )


def test_agents_md_does_not_route_to_retired_owners() -> None:
    text = AGENTS.read_text(encoding="utf-8").lower()
    assert "spec2viz" not in text, "AGENTS.md still routes to the retired spec2viz"
    assert "kgdb" not in text, "AGENTS.md still routes to kgdb, absorbed by sldb"


def test_agents_md_names_the_three_layers() -> None:
    text = AGENTS.read_text(encoding="utf-8")
    for layer in ("core (núcleo)", "operación y mantenimiento", "uso"):
        assert layer in text, f"AGENTS.md does not name the layer: {layer}"
    assert "diagnostico.md" in text, "AGENTS.md does not cite the diagnostic"
