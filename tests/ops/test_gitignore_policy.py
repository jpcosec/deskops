from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_sldb_store_declaration_is_tracked_and_core_and_cache_are_ignored() -> None:
    """The `.sldb` layout policy: `.sldb/store.yaml` is versioned; `.sldb/core/`
    (the derived SQLite index, out of git since 32eb6950a, 2026-12-07) and the
    derived cache in `.sldb_cache/` are ignored. Nothing under the old
    `.sldb/runtime/` layout is tracked."""
    assert not _is_ignored(".sldb/store.yaml")
    assert _is_ignored(".sldb/core/store_index.yaml")
    assert _is_ignored(".sldb/core/models/AtomDoc.yaml")
    assert _is_ignored(".sldb/core/documents/AtomDoc.yaml")

    assert _is_tracked(".sldb/store.yaml")
    assert not _is_tracked(".sldb/core/store_index.yaml")

    assert _is_ignored(".sldb_cache/semantic_index.yaml")
    assert _is_ignored(".sldb_cache/locks/store.lock")

    assert _tracked_under(".sldb/runtime") == []


def _is_ignored(path: str) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "--quiet", path],
        cwd=ROOT,
        check=False,
    )
    return result.returncode == 0


def _is_tracked(path: str) -> bool:
    result = subprocess.run(
        ["git", "ls-files", "--error-unmatch", path],
        cwd=ROOT,
        check=False,
        capture_output=True,
    )
    return result.returncode == 0


def _tracked_under(path: str) -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", path],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.split()


def test_init_local_store_ignores_deskops_log_once(tmp_path: Path) -> None:
    from deskops.ops.bootstrap import SLDBBootstrap

    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".git").mkdir()
    boot = SLDBBootstrap()
    boot._init_store = lambda target: None  # type: ignore[method-assign]
    boot.ensure_merge_driver = lambda store: []  # type: ignore[method-assign]
    boot._register_models = lambda store: 0  # type: ignore[method-assign]

    assert boot.init_local_store(repo) == 0
    gitignore = repo / ".gitignore"
    assert gitignore.read_text().splitlines().count(".deskops.log") == 1

    assert boot.init_local_store(repo) == 0
    assert gitignore.read_text().splitlines().count(".deskops.log") == 1

    gitignore.write_text("node_modules\n.deskops.log\n")
    boot.init_local_store(repo)
    assert gitignore.read_text() == "node_modules\n.deskops.log\n"

    gitignore.write_text("node_modules")
    boot.init_local_store(repo)
    assert gitignore.read_text() == "node_modules\n.deskops.log\n"
