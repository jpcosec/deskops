"""`init` instala el merge driver de sldb en un repo git; fuera de git no escribe nada.

Especificación: operaciones.md §Salud (inicializar crea la estructura y el merge driver).
Portado de tests/acceptance/test_desk_merge_driver.py, reescrito como proceso.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from conftest import Desk

LINES = [
    ".sldb/core/store_index.yaml merge=sldb",
    ".sldb/core/models/*.yaml merge=sldb",
    ".sldb/store.yaml merge=sldb",
]


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)


def _config(root: Path) -> str:
    return _git(root, "config", "--local", "--get", "merge.sldb.driver").stdout.strip()


def test_init_installs_the_merge_driver_in_a_git_desk(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    assert _git(root, "init", "-q").returncode == 0
    Desk(root).run("init", str(root))
    attrs = (root / ".gitattributes").read_text().splitlines()
    assert all(line in attrs for line in LINES)
    assert _config(root)


def test_init_outside_git_writes_no_gitattributes(tmp_path: Path) -> None:
    Desk(tmp_path).run("init", str(tmp_path))
    assert not (tmp_path / ".gitattributes").exists()


def test_desk_update_apply_installs_a_missing_driver_and_is_idempotent(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    assert _git(root, "init", "-q").returncode == 0
    desk = Desk(root)
    desk.run("init", str(root))
    (root / ".gitattributes").unlink()
    _git(root, "config", "--local", "--unset", "merge.sldb.driver")
    assert not _config(root)

    desk.run("desk", "update", "--apply")
    attrs = (root / ".gitattributes").read_text().splitlines()
    assert all(line in attrs for line in LINES)
    assert _config(root)
    before = (root / ".gitattributes").read_text()
    desk.run("desk", "update", "--apply")
    assert (root / ".gitattributes").read_text() == before
