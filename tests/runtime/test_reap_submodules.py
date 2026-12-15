"""The reap removes an executor worktree that contains submodules (ftcourier 2026-11-30).

git refuses `worktree remove` for any worktree with submodules; when the worktree has nothing
uncommitted, the reap retries with --force instead of leaving it for a manual removal.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from deskops.runtime.dispatch import _remove_worktree, _worktree_path


def _git(cwd: Path, *argv: str) -> str:
    result = subprocess.run(
        ["git", "-c", "protocol.file.allow=always", "-c", "user.email=a@b", "-c", "user.name=A", *argv],
        cwd=cwd,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def _repo(path: Path) -> Path:
    path.mkdir()
    _git(path, "init", "-q", "-b", "main")
    (path / "seed.txt").write_text("seed\n")
    _git(path, "add", "seed.txt")
    _git(path, "commit", "-q", "-m", "seed")
    return path


def test_reap_removes_a_clean_worktree_with_submodules(tmp_path: Path) -> None:
    shared = _repo(tmp_path / "shared")
    root = _repo(tmp_path / "repo")
    _git(root, "submodule", "add", "-q", str(shared), "shared")
    _git(root, "commit", "-q", "-m", "submodule")
    name = "deskops-e-1"
    path = _worktree_path(root, name)
    _git(root, "worktree", "add", "-q", "-b", f"deskops/{name}", str(path))
    _git(path, "submodule", "update", "--init", "-q")

    assert _remove_worktree(root, name) is None
    assert not path.exists()


def test_reap_keeps_a_worktree_with_submodules_and_uncommitted_changes(tmp_path: Path) -> None:
    shared = _repo(tmp_path / "shared")
    root = _repo(tmp_path / "repo")
    _git(root, "submodule", "add", "-q", str(shared), "shared")
    _git(root, "commit", "-q", "-m", "submodule")
    name = "deskops-e-2"
    path = _worktree_path(root, name)
    _git(root, "worktree", "add", "-q", "-b", f"deskops/{name}", str(path))
    _git(path, "submodule", "update", "--init", "-q")
    (path / "seed.txt").write_text("cambio sin commitear\n")

    assert _remove_worktree(root, name) is not None
    assert path.exists()
