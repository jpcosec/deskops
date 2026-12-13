from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from deskops.ops.desk_inspection import desk_doc_is_modeled_by_sldb
from deskops.surfaces.cli.main import main


def _init_repo(root: Path, capsys) -> None:
    root.mkdir()
    assert main(["init", str(root)]) == 0
    capsys.readouterr()


def _write(path: Path, content: str = "# Note\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _seed_unmodeled_docs(root: Path) -> None:
    _write(root / "desk" / "drawer" / "features" / "future-work.md")
    _write(root / "desk" / "drawer" / "issues" / "issue-loose-problem.md")
    _write(root / "desk" / "drawer" / "stress-tests" / "st-01.md")
    _write(root / "desk" / "inbox" / "20260902-000000-suggestion-ignore-me.md")
    _write(root / "desk" / "issues" / "issue-non-modeled.md")
    _write(root / "desk" / "features" / "future-surface.md")
    _write(root / "desk" / "logbook" / "README.md")
    _write(root / "desk" / "METHODOLOGY.md")


def _mock_store_check(monkeypatch, tracked_docs: list[str]) -> None:
    payload = {
        "models": [
            {
                "documents": [{"path": path, "note": "ok"} for path in tracked_docs],
            }
        ]
    }

    monkeypatch.setattr("sldb.api.check_store", lambda *a, **k: payload)


def _prepare_current_modeled_surfaces(root: Path) -> list[str]:
    _write(root / "desk" / "rituals" / "phase.md", "# Phase\n")
    return [
        "desk/tasks/Board.md",
        "desk/contexts/pills.md",
        "desk/rituals/execution.md",
        "desk/rituals/testing.md",
        "desk/rituals/closeout.md",
        "desk/rituals/phase.md",
    ]


def test_doctor_accepts_deskless_root_without_crashing(tmp_path: Path) -> None:
    root = tmp_path / "empty"
    root.mkdir()
    env = dict(os.environ)
    repo_root = str(Path(__file__).resolve().parents[1])
    env["PYTHONPATH"] = repo_root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")

    result = subprocess.run(
        [sys.executable, "-m", "deskops", "doctor", "--root", str(root)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )

    assert result.returncode == 0
    assert "No desk at" in result.stdout
    assert "this repository has no desk/" in result.stdout
    assert "Missing desk structure" not in result.stdout
    assert "Unexpected:" not in result.stdout
    assert "Unexpected:" not in result.stderr


def test_workspace_classifies_unmodeled_and_modeled_desk_docs(tmp_path: Path) -> None:
    root = tmp_path / "project"
    desk_dir = root / "desk"

    unmodeled_paths = [
        desk_dir / "drawer" / "features" / "future-work.md",
        desk_dir / "drawer" / "issues" / "issue-loose-problem.md",
        desk_dir / "drawer" / "stress-tests" / "st-01.md",
        desk_dir / "inbox" / "20260902-000000-suggestion-ignore-me.md",
        desk_dir / "issues" / "issue-non-modeled.md",
        desk_dir / "features" / "future-surface.md",
        desk_dir / "logbook" / "README.md",
        desk_dir / "METHODOLOGY.md",
    ]
    modeled_paths = [
        desk_dir / "tasks" / "task-real.md",
        desk_dir / "contexts" / "pill-real.md",
        desk_dir / "rituals" / "phase.md",
    ]

    for path in unmodeled_paths:
        assert desk_doc_is_modeled_by_sldb(root, path) is False
    for path in modeled_paths:
        assert desk_doc_is_modeled_by_sldb(root, path) is True


def test_doctor_ignores_intentionally_unmodeled_surfaces(tmp_path: Path, monkeypatch, capsys) -> None:
    root = tmp_path / "project"
    _init_repo(root, capsys)
    tracked_docs = _prepare_current_modeled_surfaces(root)
    _mock_store_check(monkeypatch, tracked_docs)
    _seed_unmodeled_docs(root)

    assert main(["doctor", "--root", str(root)]) == 0
    out, _ = capsys.readouterr()
    assert "Desk is healthy. No issues found." in out
    assert "Untracked" not in out


def test_doctor_reports_only_untracked_sldb_modeled_surfaces(tmp_path: Path, monkeypatch, capsys) -> None:
    root = tmp_path / "project"
    _init_repo(root, capsys)
    tracked_docs = _prepare_current_modeled_surfaces(root)
    _mock_store_check(monkeypatch, tracked_docs)
    _seed_unmodeled_docs(root)
    _write(root / "desk" / "tasks" / "untracked-task.md", "# Untracked\n")

    # Only the modeled surface is reported, and as an alert: nothing is broken.
    assert main(["doctor", "--root", str(root)]) == 0
    out, _ = capsys.readouterr()

    assert "Not tracked yet: desk/tasks/untracked-task.md" in out
    for unmodeled in ("drawer/features", "inbox/", "issues/", "features/", "logbook/", "METHODOLOGY.md"):
        assert unmodeled not in out
