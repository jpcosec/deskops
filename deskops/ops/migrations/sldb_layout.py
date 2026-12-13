"""Detect the pre-c420809c `.sldb` layout signal that still remains (a journal inside `.sldb/`)
and name its remedy.

`.sldb/runtime/` is not a signal: a consumer desk's graph tooling (e.g. the KGDB graph snapshot
that `make codigo-doc` writes) legitimately produces its derived output there, and ignoring that
derived output in `.gitignore` is correct. `.sldb/core/` holds sldb's derived SQLite index:
ignoring it is the policy too.
"""

from __future__ import annotations

from pathlib import Path


def old_layout_signals(repo_root: Path) -> list[str]:
    """The old-layout signals present in `repo_root`; empty when there is no `.sldb/` or it is migrated."""
    store = repo_root / ".sldb"
    signals: list[str] = []
    if store.is_dir() and (store / "journal").exists():
        signals.append(".sldb/journal exists")
    return signals


def remedy(repo_root: Path) -> str:
    return f"sldb stores migrate-layout --store {repo_root / '.sldb'}"


def old_layout_message(repo_root: Path) -> str | None:
    signals = old_layout_signals(repo_root)
    if not signals:
        return None
    return f"old .sldb layout ({'; '.join(signals)}): run {remedy(repo_root)}"
