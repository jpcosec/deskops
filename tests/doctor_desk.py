"""Shared scaffolding for the ``deskops doctor`` tests (retirement of the old suite).

`init_repo` seeds a desk by hand, `prepare_current_modeled_surfaces` writes the
modeled rituals a seeded desk carries, and `desk`/`doctor`/`store_check_says`
run doctor over it with a controlled ``sldb.api.check_store``.
"""

from __future__ import annotations

from pathlib import Path

from deskops.surfaces.cli.main import main


def init_repo(root: Path, capsys) -> None:
    root.mkdir()
    assert main(["init", str(root)]) == 0
    capsys.readouterr()


def write(path: Path, content: str = "# Note\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def prepare_current_modeled_surfaces(root: Path) -> list[str]:
    write(root / "desk" / "rituals" / "phase.md", "# Phase\n")
    return [
        "desk/tasks/Board.md",
        "desk/contexts/pills.md",
        "desk/rituals/execution.md",
        "desk/rituals/testing.md",
        "desk/rituals/closeout.md",
        "desk/rituals/phase.md",
    ]


def store_check_says(monkeypatch, documents: list[dict], **store: object) -> None:
    # A model deskops does not own, so the placeholder Markdown is not read as a TaskDoc.
    payload = {"models": [{"name": "NoteDoc", "documents": documents}], **store}

    monkeypatch.setattr("sldb.api.check_store", lambda *a, **k: payload)


def desk(tmp_path: Path, capsys) -> tuple[Path, list[dict]]:
    root = tmp_path / "project"
    init_repo(root, capsys)
    return root, [{"path": p, "note": "ok"} for p in prepare_current_modeled_surfaces(root)]


def doctor(root: Path, capsys, *extra: str) -> tuple[int, str]:
    code = main(["doctor", "--root", str(root), *extra])
    return code, capsys.readouterr().out
