"""deskops through a store's resident (`sldb.resident`): the entry point imports neither deskops'
CLI nor sldb's library nor pydantic, and a command a resident runs prints, exits and writes
exactly what the same command prints, exits and writes in process (`SLDB_NO_RESIDENT=1`)."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.conftest import SLDB_SRC

REPO = Path(__file__).resolve().parents[2]


def _env(home: Path, resident: bool) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k != "SLDB_NO_RESIDENT"}
    paths = [str(SLDB_SRC)] if SLDB_SRC is not None else []
    env.update(
        HOME=str(home),
        PYTHONPATH=os.pathsep.join([*paths, str(REPO)]),
        SLDB_RESIDENT_IDLE="60",
        GIT_AUTHOR_NAME="t",
        GIT_AUTHOR_EMAIL="t@t",
        GIT_COMMITTER_NAME="t",
        GIT_COMMITTER_EMAIL="t@t",
    )
    if not resident:
        env["SLDB_NO_RESIDENT"] = "1"
    return env


def deskops(root: Path, home: Path, *args: str, resident: bool) -> tuple[int, str, str]:
    done = subprocess.run(
        [sys.executable, "-m", "deskops", *args],
        cwd=root,
        env=_env(home, resident),
        capture_output=True,
        text=True,
        timeout=300,
    )
    return done.returncode, done.stdout, done.stderr


def _residents(root: Path) -> list[int]:
    found = subprocess.run(
        ["pgrep", "-f", f"sldb[.]resident[.]start .*--root {root}( |$)"], capture_output=True, text=True
    )
    return [int(p) for p in found.stdout.split()]


def _warm(root: Path, home: Path) -> None:
    deskops(root, home, "--help", resident=True)
    end = time.monotonic() + 60
    while time.monotonic() < end:
        if _residents(root) and deskops(root, home, "list", "tasks", resident=True)[0] == 0:
            return
        time.sleep(0.1)
    raise AssertionError("the resident did not start")


@pytest.fixture(scope="module")
def desks(tmp_path_factory):
    """Two copies of one synthetic desk (`deskops init` + two tasks): one for in-process runs,
    one for its resident."""
    base = tmp_path_factory.mktemp("resident")
    home = base / "home"
    home.mkdir()
    seed = base / "seed"
    seed.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=seed, check=True)
    assert deskops(seed, home, "init", resident=False)[0] == 0
    for n in (1, 2):
        assert (
            deskops(
                seed,
                home,
                "add",
                "task",
                "--title",
                f"Tarea {n}",
                "--why",
                "w",
                "--goal",
                "g",
                "--done-when",
                "d",
                resident=False,
            )[0]
            == 0
        )
    local, served = base / "local", base / "served"
    shutil.copytree(seed, local, symlinks=True)
    shutil.copytree(seed, served, symlinks=True)
    _warm(served, home)
    yield local, served, home
    end = time.monotonic() + 30
    while _residents(served) and time.monotonic() < end:
        for pid in _residents(served):
            os.kill(pid, signal.SIGTERM)
        time.sleep(0.2)


def _same(desks, *args: str) -> tuple[int, str, str]:
    local, served, home = desks
    a = deskops(local, home, *args, resident=False)
    b = deskops(served, home, *args, resident=True)
    norm = lambda r, root: (r[0], r[1].replace(str(root), "<root>"), r[2].replace(str(root), "<root>"))  # noqa: E731
    assert norm(b, served) == norm(a, local)
    return a


READS = [
    ("--help",),
    ("list", "tasks"),
    ("list", "tasks", "--format", "json"),
    ("view", "board"),
    ("view", "board", "--format", "json"),
    ("show", "task", "task-tarea-1"),
    ("show", "task", "nope"),
    ("next", "task-tarea-2"),
    ("add", "task"),
    ("bogus",),
]


@pytest.mark.parametrize("args", READS)
def test_a_read_is_identical_through_the_resident(desks, args):
    _same(desks, *args)


def test_writes_and_hand_edits_are_identical_through_the_resident(desks):
    local, served, _ = desks
    assert _same(desks, "add", "task", "--title", "Tarea tres", "--why", "w", "--goal", "g", "--done-when", "d")[0] == 0
    _same(desks, "list", "tasks")
    for root in (local, served):
        task = root / "desk" / "tasks" / "task-tarea-tres.md"
        task.write_text(
            task.read_text(encoding="utf-8").replace("Tarea tres", "Tarea tres editada a mano"), encoding="utf-8"
        )
    _same(desks, "show", "task", "task-tarea-tres")
    _same(desks, "view", "board")
    assert _same(desks, "edit", "task", "task-tarea-tres", "goal", "otra meta")[0] == 0
    _same(desks, "show", "task", "task-tarea-tres")
    # Never two residents for one desk, and one is serving at the end. A single look raced a
    # resident that was restarting after the hand edit and counted 0 (2 runs in 5, 2026-12-15).
    end = time.monotonic() + 10
    while True:
        running = _residents(served)
        assert len(running) <= 1, running
        if running or time.monotonic() > end:
            break
        time.sleep(0.1)
    assert len(running) == 1


def test_the_resident_answers_instead_of_a_new_process(desks):
    """The best of three `--help` runs through the resident takes less than half the best of
    three in process (about 50 ms against 500 ms on a laptop): it was not started again."""
    local, served, home = desks

    def best(root, resident):
        times = []
        for _ in range(3):
            start = time.perf_counter()
            assert deskops(root, home, "--help", resident=resident)[0] == 0
            times.append(time.perf_counter() - start)
        return min(times)

    assert best(served, True) < best(local, False) / 2


def test_the_entry_point_imports_no_library():
    probe = (
        "import sys, deskops.surfaces.cli.thin; "
        "print(sorted(m for m in sys.modules if m.split('.')[0] in ('pydantic', 'yaml')"
        " or m.startswith(('sldb.api', 'sldb.core', 'sldb.store', 'deskops.surfaces.cli.main', 'deskops.core.models'))))"
    )
    paths = [str(SLDB_SRC)] if SLDB_SRC is not None else []
    done = subprocess.run(
        [sys.executable, "-c", probe],
        env={**os.environ, "PYTHONPATH": os.pathsep.join([*paths, str(REPO)])},
        capture_output=True,
        text=True,
        check=True,
    )
    assert done.stdout.strip() == "[]"


def test_a_cached_parser_hands_each_command_its_own_list_defaults():
    from deskops.surfaces.cli.main import _fresh_containers, _parser

    first = _parser().parse_args(["add", "task", "--title", "x"])
    _fresh_containers(first)
    for value in vars(first).values():
        if isinstance(value, list):
            value.append("leak")
    second = _parser().parse_args(["add", "task", "--title", "x"])
    _fresh_containers(second)
    assert not any(isinstance(v, list) and "leak" in v for v in vars(second).values())
