"""El HOME de la suite es temporal: ni init ni bootstrap tocan el store global real."""

from __future__ import annotations

import hashlib
import os
import pwd
import subprocess
from pathlib import Path

from conftest import CLI

REAL_HOME = Path(pwd.getpwuid(os.getuid()).pw_dir)


def _global_store_hash() -> str | None:
    # The global store's derived index is `core/index.sqlite` (sldb's store
    # layout); hash it together with `core/store_index.yaml` when a store
    # still carries the legacy file, so neither write goes unnoticed.
    core = REAL_HOME / ".sldb" / "core"
    parts = [
        hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (core / "index.sqlite", core / "store_index.yaml")
        if path.exists()
    ]
    if not parts:
        return None
    return hashlib.sha256("".join(parts).encode()).hexdigest()


def test_home_is_isolated_from_the_real_home() -> None:
    assert Path.home() != REAL_HOME
    assert Path.home().is_dir()
    assert (Path.home() / ".gitconfig").exists()


def test_deskops_init_does_not_touch_the_real_global_store(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    before = _global_store_hash()

    result = subprocess.run(
        [*CLI, "init", str(root)],
        cwd=root,
        capture_output=True,
        text=True,
        env={**os.environ},
    )

    assert result.returncode == 0, result.stderr or result.stdout
    assert _global_store_hash() == before
    assert (Path.home() / ".sldb" / "core" / "index.sqlite").exists()
