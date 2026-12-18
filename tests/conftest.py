from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

# Where the sibling sldb lives for the tests. ``SLDB_SRC`` (the ``src`` directory of an sldb
# checkout) wins and must exist; without it the sibling checkout ``../sldb/src`` is used when it
# exists. The path goes first on ``sys.path`` here, once: conftest loads before any test module,
# also when a single file is run (``python -m pytest tests/<file>``), so no test repeats it.
# Run against another sldb: ``SLDB_SRC=/path/to/sldb/src python -m pytest -q tests/<file>``.
_SIBLING_SLDB_SRC = Path(__file__).resolve().parents[2] / "sldb" / "src"


def resolve_sldb_src() -> Path | None:
    """The sldb ``src`` the tests import: ``$SLDB_SRC``, else the sibling checkout if present."""
    declared = os.environ.get("SLDB_SRC")
    if declared:
        path = Path(declared).expanduser()
        if not path.is_dir():
            raise pytest.UsageError(f"SLDB_SRC={declared} does not exist")
        return path.resolve()
    return _SIBLING_SLDB_SRC if _SIBLING_SLDB_SRC.is_dir() else None


SLDB_SRC = resolve_sldb_src()
if SLDB_SRC is not None and str(SLDB_SRC) not in sys.path:
    sys.path.insert(0, str(SLDB_SRC))

# Every `python -m deskops` a test starts runs in its own process, never in a store's resident
# (sldb.resident); tests/test_resident_client.py drops it for the runs it sends to one.
os.environ.setdefault("SLDB_NO_RESIDENT", "1")


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--update-golden",
        action="store_true",
        default=False,
        help="Rewrite the committed golden output fixtures from the current behavior.",
    )
    parser.addoption(
        "--rss-report",
        nargs="?",
        const="rss-report.jsonl",
        default=None,
        metavar="PATH",
        help="Measure per-test RSS growth (VmRSS at each test teardown) and append JSONL rows to PATH.",
    )


def _rss_mb() -> float:
    """Current VmRSS of this process in MB (Linux); ru_maxrss fallback elsewhere."""
    try:
        for line in Path("/proc/self/status").read_text(encoding="utf-8").splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    except (OSError, ValueError, IndexError):
        pass
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


_RSS_ROWS: list[tuple[str, float]] = []


def pytest_runtest_teardown(item: pytest.Item) -> None:
    if item.config.getoption("rss_report") is not None:
        _RSS_ROWS.append((item.nodeid, _rss_mb()))


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    path = session.config.getoption("rss_report")
    if path is None or not _RSS_ROWS:
        return
    import json

    peak = max(rss for _, rss in _RSS_ROWS)
    previous = 0.0
    rows = []
    for nodeid, rss in _RSS_ROWS:
        rows.append(
            {"nodeid": nodeid, "rss_mb": round(rss, 1), "growth_mb": round(rss - previous, 1), "pid": os.getpid()}
        )
        previous = rss
    with Path(path).open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")
        handle.write(
            json.dumps(
                {
                    "summary": True,
                    "pid": os.getpid(),
                    "tests": len(rows),
                    "final_mb": round(rows[-1]["rss_mb"], 1),
                    "peak_mb": round(peak, 1),
                }
            )
            + "\n"
        )


def pytest_configure(config: pytest.Config) -> None:
    """HOME is a throwaway directory for the whole session, not only per test.

    Session and module fixtures run before the autouse ``_isolated_home`` below, so without
    this a fixture that builds a desk (``deskops init``) writes and locks the real ~/.sldb
    ("Store at ~/.sldb is busy" when another process holds it). Each test still gets its own
    HOME from ``_isolated_home``.
    """
    import tempfile

    home = Path(tempfile.mkdtemp(prefix="deskops-test-home-"))
    (home / ".gitconfig").write_text(
        "[user]\n\tname = Deskops Test\n\temail = test@example.com\n",
        encoding="utf-8",
    )
    os.environ["HOME"] = str(home)


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point HOME at a throwaway directory so no test writes the real ~/.sldb.

    Subprocesses inherit the patched environment, so `python -m deskops` also
    builds its global store under the fake home. Git gets a user identity from
    the fake home's .gitconfig; the real one is not consulted.
    """
    home = tmp_path / "home"
    home.mkdir()
    (home / ".gitconfig").write_text(
        "[user]\n\tname = Deskops Test\n\temail = test@example.com\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("HOME", str(home))
    assert Path.home() == home
    return home


def _clear_global_caches_now() -> None:
    """Empty every process-global cache keyed by a test's throwaway store.

    Each test builds its store under a new temporary path, so a cache keyed by store path
    keeps every finished test's store alive for the whole worker unless it is emptied
    (a single file of 21 tests reached 1.4 GB on 2026-12-15). sldb.api.forget_process_caches
    knows all of sldb's caches; deskops keeps none of its own.
    """
    from sldb.api import forget_process_caches

    forget_process_caches()


@pytest.fixture(autouse=True)
def _clear_global_caches():
    yield
    _clear_global_caches_now()


def _git(root: Path, *argv: str) -> None:
    subprocess.run(["git", *argv], cwd=root, check=True, capture_output=True, text=True)


@pytest.fixture
def git_repo(tmp_path: Path) -> Path:
    """Un repo git temporal: `git init` en `main`, usuario de prueba y un commit inicial."""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    _git(root, "add", "seed.txt")
    _git(root, "commit", "-q", "-m", "seed")
    return root
