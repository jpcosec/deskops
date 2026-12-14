from __future__ import annotations

import contextlib
import io
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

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

    The doc_access caches added after the autouse fixture existed
    (_MODEL_BASES/_INDEXED_PAYLOADS, c9e179245) and the service caches keyed by
    per-test paths (_TARGET_IDENTITIES/_ATOM_STEMS) must be listed here too:
    an unlisted cache keeps each test's store payloads alive for the whole
    worker process, which is how a -n 4 run reached ~6 GB of RSS.
    """
    from sldb.cli import alert_sink
    from sldb.store import built_cache, runtime_cache
    from sldb.store import io as store_io

    from deskops.core import atoms as atoms_service
    from deskops.core import closure as closure_service
    from deskops.core import doc_access

    runtime_cache.invalidate_runtime_cache()
    store_io.invalidate_index_cache()
    built_cache.clear()
    alert_sink.forget()
    doc_access._DOC_PAYLOADS.clear()
    doc_access._READ_HASHES.clear()
    doc_access._INDEX_ENTRIES.clear()
    doc_access._MODEL_BASES.clear()
    doc_access._INDEXED_PAYLOADS.clear()
    closure_service._TARGET_IDENTITIES.clear()
    atoms_service._ATOM_STEMS.clear()


@pytest.fixture(autouse=True)
def _clear_global_caches():
    """Empty the process-global sldb and deskops caches after each test.

    Without it a whole-suite run in one process keeps every test's store alive and grows to GBs.
    """
    yield
    _clear_global_caches_now()


def _git(root: Path, *argv: str) -> None:
    subprocess.run(["git", *argv], cwd=root, check=True, capture_output=True, text=True)


@pytest.fixture(params=["warm", "cold"])
def sldb_cache(request, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Prepare a desk's sldb cache for the run: warm keeps it, cold starts from nothing.

    Cold is the clean-clone case (H1-H3 reproduction): the store's `.sldb_cache/` is gone and
    `XDG_CACHE_HOME` points at an empty directory. Call the fixture with the desk root after it
    exists; it returns whether the run is cold.
    """
    cache_home = tmp_path / "xdg-cache"
    cache_home.mkdir()
    monkeypatch.setenv("XDG_CACHE_HOME", str(cache_home))

    def prepare(root: Path) -> bool:
        cold = request.param == "cold"
        if cold:
            shutil.rmtree(Path(root) / ".sldb_cache", ignore_errors=True)
            shutil.rmtree(cache_home, ignore_errors=True)
            cache_home.mkdir()
        return cold

    return prepare


@pytest.fixture(scope="session")
def _lifecycle_desk_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One initialized desk (store, scaffold, lifecycle graph), built once per session."""
    from deskops.core.atom_tags import sync_tag_declaration
    from deskops.core.lifecycle import write_lifecycle_graph
    from deskops.operations import DeskopsOperations
    from deskops.ops.bootstrap import SLDBBootstrap
    from deskops.ops.desk_seed import declare_desk_graph, seed_desk

    root = tmp_path_factory.mktemp("lifecycle-desk-template") / "repo"
    root.mkdir()
    with contextlib.redirect_stdout(io.StringIO()):
        assert SLDBBootstrap().init_local_store(root) == 0
    seed_desk(root)
    write_lifecycle_graph(root, seeder=DeskopsOperations(root))
    # `deskops init` also declares the seeded tag namespaces in .sldb/store.yaml (CC35d resto);
    # without this step the template is not "as deskops init leaves it" and desk update repairs it.
    sync_tag_declaration(root)
    declare_desk_graph(root)
    # `init` no longer links the owner store, but these lifecycle desks exercise the
    # linked-rules path on purpose, so link the package store of this checkout by hand.
    # The template is copied to each test's own tmp_path, at a different depth: a link
    # recorded relative to the template root would not resolve from the copy, and the
    # copied desk would lose the linked package store (its rules and graph). Record the
    # owner link absolute so every copy still resolves it.
    from deskops.core.paths import package_pythonpath

    owner = Path(package_pythonpath()) / ".sldb"
    if owner.exists():
        from sldb.api import link_store

        with contextlib.redirect_stdout(io.StringIO()):
            link_store(root / ".sldb", owner, "deskops", replace=True, raw=str(owner))
    return root


@pytest.fixture
def lifecycle_desk(tmp_path: Path, _lifecycle_desk_template: Path) -> Path:
    """A git repo (one empty seed commit; the desk itself is not committed) whose store
    carries the lifecycle graph, as `deskops init` leaves it."""
    root = tmp_path / "repo"
    shutil.copytree(_lifecycle_desk_template, root)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")
    _git(root, "commit", "--allow-empty", "-q", "-m", "seed")
    # `deskops init` inside a git repo leaves sldb's merge driver installed; the template was
    # initialised outside git, so install it as init would.
    from deskops.ops.bootstrap import SLDBBootstrap

    SLDBBootstrap().ensure_merge_driver(root / ".sldb")
    return root


# --- suite por capa (tests/README.md): fixtures `desk`, `git_repo` y `no_subprocess` ---


class ExampleDesk(NamedTuple):
    """Un desk recién inicializado (`deskops init`) con una tarea mínima creada."""

    root: Path
    task_id: str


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


@pytest.fixture
def desk(tmp_path: Path, _lifecycle_desk_template: Path) -> ExampleDesk:
    """`deskops init` en `tmp_path` más una tarea `task.code` mínima creada.

    El template de sesión es lo que `deskops init` deja en disco (store, scaffold,
    grafo de lifecycle y declaraciones del store, ver `_lifecycle_desk_template`);
    la tarea se crea con la misma operación que `deskops add task --task-type code`
    (`DeskopsOperations.create_task_bundle`), sin subproceso: título, goal, scope y
    validation mínimos. Devuelve el `root` del repo y el `task_id` creado.
    """
    from deskops.operations import DeskopsOperations

    root = tmp_path / "repo"
    shutil.copytree(_lifecycle_desk_template, root, ignore=shutil.ignore_patterns(".sldb_cache"))
    bundle = DeskopsOperations(root).create_task_bundle(
        {
            "title": "Tarea de ejemplo",
            "goal": "goal de ejemplo",
            "scope": "alcance de ejemplo",
            "validation": ["pytest"],
            "task_type": "task.code",
        }
    )
    assert (root / "desk" / "tasks" / f"{bundle.task_id}.md").is_file()
    return ExampleDesk(root=root, task_id=bundle.task_id)


def _subprocess_forbidden(*args: object, **kwargs: object) -> None:
    raise AssertionError(
        "subprocess está prohibido en los tests del núcleo (tests/core): "
        "el código bajo prueba debe correr en proceso, sin subprocesos"
    )


@pytest.fixture
def no_subprocess(monkeypatch: pytest.MonkeyPatch) -> None:
    """`subprocess.run`/`Popen`/`check_output` fallan: ban explícito para un test.

    En `tests/core` este ban es además autouse durante la llamada del test (ver
    `tests/core/conftest.py`); pedir la fixture a mano sirve fuera de `tests/core`.
    """
    monkeypatch.setattr(subprocess, "run", _subprocess_forbidden)
    monkeypatch.setattr(subprocess, "Popen", _subprocess_forbidden)
    monkeypatch.setattr(subprocess, "check_output", _subprocess_forbidden)
