"""Una tarea cuyo código vive en otro repo del registro cierra citando `<repo>:<sha>`."""

from __future__ import annotations

import subprocess
from pathlib import Path

from deskops.operations import interface  # noqa: F401  loads the operations in order
from deskops.operations.closeout import _is_ancestor


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _repo_with_commit(path: Path) -> str:  # content = the repo name, so shas differ
    path.mkdir(parents=True)
    _git(path, "init", "-q")
    (path / "a.txt").write_text(f"{path.name}\n")
    _git(path, "add", "a.txt")
    _git(path, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "a")
    return _git(path, "rev-parse", "--short", "HEAD")


def test_a_commit_of_a_registered_repo_counts_as_evidence(tmp_path: Path) -> None:
    desk = tmp_path / "desk-repo"
    _repo_with_commit(desk)
    sha = _repo_with_commit(tmp_path / "otro")
    registry = desk / "desk" / "registry"
    registry.mkdir(parents=True)
    (registry / "repo-otro.md").write_text(
        "---\nid: repo-otro\npath: ../otro\nstatus: active\ntags: []\nowns_paths: []\nowns_topics: []\n---\n\n"
        "# Repository: otro\n\n## Description\n\nOtro repo.\n"
    )
    assert _is_ancestor(desk, f"repo-otro:{sha}")
    assert _is_ancestor(desk, f"otro:{sha}")
    assert not _is_ancestor(desk, sha)  # a bare sha is looked up in the desk's own repo
    assert not _is_ancestor(desk, f"no-registrado:{sha}")
    assert not _is_ancestor(desk, "repo-otro:0000000")


def test_a_test_file_of_a_registered_repo_counts_as_test_evidence(tmp_path: Path) -> None:
    from deskops.operations.closeout import _is_test_file

    desk = tmp_path / "desk-repo"
    _repo_with_commit(desk)
    other = tmp_path / "otro"
    _repo_with_commit(other)
    (other / "tests").mkdir()
    (other / "tests" / "e2e_export.py").write_text("def test_x():\n    pass\n")
    registry = desk / "desk" / "registry"
    registry.mkdir(parents=True)
    (registry / "repo-otro.md").write_text(
        "---\nid: repo-otro\npath: ../otro\nstatus: active\ntags: []\nowns_paths: []\nowns_topics: []\n---\n\n"
        "# Repository: otro\n\n## Description\n\nOtro repo.\n"
    )
    assert _is_test_file(desk, "repo-otro:tests/e2e_export.py")
    assert _is_test_file(desk, "otro:tests/e2e_export.py")
    assert not _is_test_file(desk, "repo-otro:tests/no_existe.py")
    assert not _is_test_file(desk, "no-registrado:tests/e2e_export.py")
