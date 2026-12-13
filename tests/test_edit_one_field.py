"""`deskops edit` touches the field it names: it does not seed the desk."""

from __future__ import annotations

from pathlib import Path

from deskops.surfaces.cli.main import main


def _desk_with_task(tmp_path: Path) -> Path:
    assert main(["init", str(tmp_path)]) == 0
    assert (
        main(
            [
                "add",
                "task",
                "--root",
                str(tmp_path),
                "--title",
                "Una",
                "--why",
                "w",
                "--goal",
                "g",
                "--scope",
                "s",
                "--implementation-path",
                "i",
                "--done-when",
                "d",
                "--validation",
                "pytest",
                "--task-type",
                "task.code",
            ]
        )
        == 0
    )
    return tmp_path / "desk" / "tasks" / "task-una.md"


def test_edit_does_not_seed_missing_lifecycle_files(tmp_path: Path) -> None:
    task = _desk_with_task(tmp_path)
    lifecycle = tmp_path / "desk" / "lifecycle"
    victim = next(iter(sorted(lifecycle.glob("*.md"))))
    victim.unlink()
    before = {p.relative_to(tmp_path).as_posix() for p in (tmp_path / "desk").rglob("*") if p.is_file()}

    assert main(["edit", "task", "task-una", "goal", "a different goal", "--root", str(tmp_path)]) == 0

    after = {p.relative_to(tmp_path).as_posix() for p in (tmp_path / "desk").rglob("*") if p.is_file()}
    assert after == before
    assert not victim.exists()
    assert "a different goal" in task.read_text(encoding="utf-8")
