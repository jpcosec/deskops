"""`deskops integrate` against real git, a real desk and a bare remote in tmp_path."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from tests.activation_receipts import accept_receipts

ROOT = Path(__file__).resolve().parents[1]
TASK = "task-foo"
BRANCH = "main"


def _git(cwd: Path, *argv: str) -> str:
    result = subprocess.run(["git", *argv], cwd=cwd, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def _cli(
    root: Path, *argv: str, env: dict[str, str] | None = None, check: bool = True
) -> subprocess.CompletedProcess[str]:
    full_env = {k: v for k, v in os.environ.items() if not k.startswith("DESKOPS_")}
    full_env["PYTHONPATH"] = str(ROOT) + os.pathsep + full_env.get("PYTHONPATH", "")
    full_env.update(env or {})
    result = subprocess.run(
        [sys.executable, "-m", "deskops", *argv], cwd=root, capture_output=True, text=True, env=full_env
    )
    if check:
        assert result.returncode == 0, result.stderr or result.stdout
    return result


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _configure(root: Path, suite: list[str] | None = None, **extra: object) -> None:
    config_path = root / "desk" / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["queue_min_available_gb"] = 0
    config["queue_max_psi_avg60"] = 101
    config["integrate"] = {
        "remote_url": str(root.parent / "remote.git"),
        "branch": BRANCH,
        "suite": suite or ["sh", "-c", "exit 0"],
        **extra,
    }
    config_path.write_text(json.dumps(config), encoding="utf-8")


def _build(tmp_path: Path) -> tuple[Path, Path]:
    """Build once (slow: real `deskops init` and lifecycle): (unclosed snapshot, closed repo), each with its remote."""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", BRANCH)
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")
    _write(root / "seed.txt", "seed\n")
    _git(root, "add", "seed.txt")
    _git(root, "commit", "-q", "-m", "seed")
    _cli(root, "init", str(root))
    _cli(
        root,
        "add",
        "atom",
        "--root",
        str(root),
        "--title",
        "Integrate evidence",
        "--five-wh-one-plus",
        "what",
        "--answer",
        "The integration is exercised against a bare remote.",
    )
    _cli(
        root,
        "add",
        "task",
        "--root",
        str(root),
        json.dumps(
            {
                "id": TASK,
                "title": "Foo",
                "goal": "g",
                "scope": "s",
                "implementation_path": "i",
                "done_when": "d",
                "validation": ["pytest"],
                "task_type": "task.code",
            }
        ),
    )
    accept_receipts(root, TASK)
    _write(root / "tests" / "test_smoke.py", "def test_smoke():\n    assert True\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    remote = tmp_path / "remote.git"
    _git(tmp_path, "init", "-q", "--bare", "-b", BRANCH, str(remote))
    _git(root, "push", "-q", str(remote), f"HEAD:{BRANCH}")

    _cli(root, "advance", "task", TASK, "--root", str(root))
    _cli(root, "advance", "task", TASK, "--root", str(root))
    _write(root / "feature.py", "VALUE = 1\n")
    _git(root, "add", "feature.py")
    _git(root, "commit", "-q", "-m", "feature")
    code = _git(root, "rev-parse", "HEAD")
    _cli(
        root,
        "edit",
        "task",
        TASK,
        "references",
        json.dumps(["desk/atoms/atom-integrate-evidence.md", "pytest tests/test_smoke.py::test_smoke", code]),
        "--root",
        str(root),
    )
    _cli(
        root, "edit", "task", TASK, "files", json.dumps(["desk/atoms/atom-integrate-evidence.md"]), "--root", str(root)
    )
    unclosed = tmp_path.parent / (tmp_path.name + "-unclosed")
    shutil.copytree(tmp_path, unclosed, symlinks=True)
    _cli(root, "closeout", "verify", "--root", str(root), "--task", TASK, check=False)
    _cli(
        root,
        "closeout",
        "commit",
        "--root",
        str(root),
        "--task",
        TASK,
        "--no-run",
        "--reason",
        "integrate test",
        "--paths",
        "desk",
        ".sldb",
    )
    return unclosed, tmp_path


@pytest.fixture(scope="module")
def _templates(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    return _build(tmp_path_factory.mktemp("integrate-template"))


def _copy(template: Path, tmp_path: Path) -> Path:
    for name in ("repo", "remote.git"):
        shutil.copytree(template / name, tmp_path / name, symlinks=True)
    root = tmp_path / "repo"
    _configure(root)
    return root


@pytest.fixture
def closed(_templates: tuple[Path, Path], tmp_path: Path) -> Path:
    return _copy(_templates[1], tmp_path)


@pytest.fixture
def unclosed(_templates: tuple[Path, Path], tmp_path: Path) -> Path:
    return _copy(_templates[0], tmp_path)


def _integrate(root: Path, *extra: str, tmpdir: Path | None = None) -> subprocess.CompletedProcess[str]:
    tmp = tmpdir or root.parent / "tmpdir"
    tmp.mkdir(exist_ok=True)
    return _cli(root, "integrate", "--task", TASK, "--root", ".", *extra, env={"TMPDIR": str(tmp)}, check=False)


def _remote_head(root: Path) -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "--verify", "-q", BRANCH], cwd=root.parent / "remote.git", capture_output=True, text=True
    )
    return result.stdout.strip() or None


def _find(root: Path, subject: str) -> str:
    return _git(root, "log", "-1", "--format=%H", "--fixed-strings", f"--grep={subject}")


def _leftovers(root: Path) -> list[str]:
    return sorted(p.name for p in (root.parent / "tmpdir").iterdir())


def _events(root: Path) -> list[str]:
    return (root / "runs" / "hooks" / "events.log").read_text(encoding="utf-8").splitlines()


PHASE = "p1"
TASK2 = "task-bar"


def _phase_repo(root: Path, *, close_second: bool = True) -> str:
    """Second closed task on top of TASK plus a Board phase declaring both tasks; returns the phase tip.

    The second task closes the synthetic way ``load_closed_task`` reads: its recorded version names the
    code commit in ``references`` and a ``closeout: task-bar`` commit deletes its document. With
    ``close_second=False`` the document stays live and unclosed instead.
    """
    _write(root / "feature2.py", "VALUE = 2\n")
    _git(root, "add", "feature2.py")
    _git(root, "commit", "-q", "-m", "feature2")
    code2 = _git(root, "rev-parse", "HEAD")
    _write(
        root / "desk" / "tasks" / f"{TASK2}.md",
        f"---\nid: {TASK2}\nreferences:\n- {code2}\n---\n\n# Bar\n",
    )
    _git(root, "add", "desk/tasks")
    _git(root, "commit", "-q", "-m", f"record {TASK2}")
    board = root / "desk" / "tasks" / "Board.md"
    text = board.read_text(encoding="utf-8")
    assert "phases: []" in text
    marker = root.parent / "fase-marker.txt"
    phases = (
        "phases:\n"
        f"- id: {PHASE}\n"
        "  tasks:\n"
        f"  - {TASK}\n"
        f"  - desk/tasks/{TASK2}.md\n"
        "  integration:\n"
        "    validation:\n"
        f'    - sh -c "echo fase >> {marker}"\n'
        '    closing_commit: "phase: p1 integracion"\n'
    )
    board.write_text(text.replace("phases: []", phases.rstrip("\n")), encoding="utf-8")
    _git(root, "add", "desk/tasks/Board.md")
    if close_second:
        _git(root, "rm", "-q", f"desk/tasks/{TASK2}.md")
        _git(root, "commit", "-q", "-m", f"closeout: {TASK2}")
    else:
        _git(root, "commit", "-q", "-m", f"board phase with {TASK2} open")
    return _git(root, "rev-parse", "HEAD")


def _integrate_phase(root: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    tmp = root.parent / "tmpdir"
    tmp.mkdir(exist_ok=True)
    return _cli(root, "integrate", "--phase", PHASE, "--root", ".", *extra, env={"TMPDIR": str(tmp)}, check=False)


def test_green_gates_push_code_and_tip(closed: Path, tmp_path: Path) -> None:
    root = closed
    tip = _git(root, "rev-parse", "HEAD")
    assert _git(root, "log", "-1", "--format=%s") == f"closeout: {TASK}"
    code = _find(root, "feature")
    result = _integrate(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip() == f"integrado {code[:12]} {tip[:12]} en {BRANCH}"
    assert _remote_head(root) == tip
    remote = root.parent / "remote.git"
    assert _git(remote, "merge-base", "--is-ancestor", code, tip) == ""
    assert _events(root)[-1].endswith(f" {TASK} integrate ok {tip[:12]}")
    assert (root / "runs" / "queue" / "logs" / f"integrate-{TASK}.log").exists()
    assert _leftovers(root) == []


def test_task_from_env_is_equivalent(closed: Path, tmp_path: Path) -> None:
    root = closed
    tmp = tmp_path / "tmpdir"
    tmp.mkdir()
    result = _cli(
        root,
        "integrate",
        "--task-from-env",
        "--root",
        ".",
        env={"DESKOPS_TASK_ID": TASK, "TMPDIR": str(tmp)},
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.startswith("integrado ")
    assert _remote_head(root) == _git(root, "rev-parse", "HEAD")


def test_dry_run_leaves_the_remote_and_prints_both_pushes(closed: Path, tmp_path: Path) -> None:
    root = closed
    before = _remote_head(root)
    tip = _git(root, "rev-parse", "HEAD")
    code = _find(root, "feature")
    tools = tmp_path / "tools"
    _git(tmp_path, "clone", "-q", str(root.parent / "remote.git"), str(tools))
    tools_before = _git(tools, "rev-parse", "HEAD")
    _configure(root, tools_checkout=str(tools))
    result = _integrate(root, "--dry-run")
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"git push origin {code}:{BRANCH}" in result.stdout
    assert f"git push origin {tip}:{BRANCH}" in result.stdout
    assert result.stdout.index(code) < result.stdout.index(tip)
    assert _remote_head(root) == before
    assert _git(tools, "rev-parse", "HEAD") == tools_before
    assert _leftovers(root) == []


def test_tools_checkout_follows_the_remote_after_push(closed: Path, tmp_path: Path) -> None:
    root = closed
    tools = tmp_path / "tools"
    _git(tmp_path, "clone", "-q", str(root.parent / "remote.git"), str(tools))
    _configure(root, tools_checkout=str(tools))
    result = _integrate(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _git(tools, "rev-parse", "HEAD") == _git(root, "rev-parse", "HEAD")


def test_failing_suite_stops_before_any_push(closed: Path, tmp_path: Path) -> None:
    root = closed
    before = _remote_head(root)
    _configure(root, suite=["sh", "-c", "echo roto; exit 1"])
    result = _integrate(root)
    assert result.returncode == 1
    assert "fallo: suite: " in result.stdout
    assert _remote_head(root) == before
    assert "roto" in (root / "runs" / "queue" / "logs" / f"integrate-{TASK}.log").read_text(encoding="utf-8")
    assert " integrate fallo:suite " in _events(root)[-1]
    assert _leftovers(root) == []


def test_suite_timeout_is_reported(closed: Path, tmp_path: Path) -> None:
    root = closed
    _configure(root, suite=["sh", "-c", "sleep 30"], suite_timeout=1)
    result = _integrate(root)
    assert result.returncode == 1
    assert "fallo: suite: timeout tras 1 s" in result.stdout


def test_suite_runs_under_the_declared_lock_with_pythonpath_of_the_copy(closed: Path, tmp_path: Path) -> None:
    root = closed
    probe = tmp_path / "probe.txt"
    lock = tmp_path / "locks" / "tests.lock"
    _configure(root, suite=["sh", "-c", f'echo "$PYTHONPATH" > {probe}'], tests_lock=str(lock))
    result = _integrate(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert lock.exists()
    assert probe.read_text(encoding="utf-8").strip().startswith(str(tmp_path / "tmpdir"))


def test_range_touching_only_desk_does_not_run_the_suite(closed: Path, tmp_path: Path) -> None:
    root = closed
    # The remote already has the code commit: what is left to publish is only the closeout (desk, .sldb, runs).
    code = _find(root, "feature")
    _git(root, "push", "-q", str(root.parent / "remote.git"), f"{code}:{BRANCH}")
    _configure(root, suite=["sh", "-c", "exit 1"])
    result = _integrate(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "integrado " in result.stdout
    assert not (root / "runs" / "queue" / "logs" / f"integrate-{TASK}.log").exists()


def test_code_already_behind_origin_main_is_not_pushed(closed: Path, tmp_path: Path) -> None:
    root = closed
    tip = _git(root, "rev-parse", "HEAD")
    code = _find(root, "feature")
    # origin/main is ahead of the code commit (it holds a descendant): pushing code:main would be non-fast-forward.
    # Rebuild the tip on top of an extra empty commit that the remote already has.
    extra = _git(root, "commit-tree", f"{code}^{{tree}}", "-p", code, "-m", "other task tip")
    tip = _git(root, "commit-tree", f"{tip}^{{tree}}", "-p", extra, "-m", f"closeout: {TASK}")
    _git(root, "reset", "-q", "--hard", tip)
    _configure(root)
    _git(root, "push", "-q", str(root.parent / "remote.git"), f"{extra}:{BRANCH}")
    result = _integrate(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"código ya en origin: {code[:12]}" in result.stdout
    assert result.stdout.strip().splitlines()[-1] == f"integrado {code[:12]} {tip[:12]} en {BRANCH}"
    assert _remote_head(root) == tip


def test_a_tip_that_is_not_fast_forward_fails(closed: Path, tmp_path: Path) -> None:
    root = closed
    side = tmp_path / "side"
    _git(tmp_path, "clone", "-q", str(root.parent / "remote.git"), str(side))
    _git(side, "config", "user.email", "o@example.com")
    _git(side, "config", "user.name", "Other")
    _git(side, "commit", "-q", "--allow-empty", "-m", "elsewhere")
    _git(side, "push", "-q", "origin", f"HEAD:{BRANCH}")
    before = _remote_head(root)
    result = _integrate(root)
    assert result.returncode == 1
    assert "fallo: fast-forward" in result.stdout
    assert _remote_head(root) == before
    assert _leftovers(root) == []


def test_a_store_path_missing_in_the_commit_fails(closed: Path, tmp_path: Path) -> None:
    root = closed
    store_path = root / ".sldb" / "store.yaml"
    store = yaml.safe_load(store_path.read_text(encoding="utf-8"))
    store["links"] = [*store.get("links", []), {"name": "ghost", "path": "ghost/absent.yaml"}]
    store_path.write_text(yaml.safe_dump(store, sort_keys=False), encoding="utf-8")
    _git(root, "add", ".sldb/store.yaml")
    _git(root, "commit", "-q", "--amend", "--no-edit")
    before = _remote_head(root)
    result = _integrate(root)
    assert result.returncode == 1
    assert "fallo: store: " in result.stdout and "ghost/absent.yaml" in result.stdout
    assert _remote_head(root) == before


def test_an_unclosed_task_exits_2(unclosed: Path, tmp_path: Path) -> None:
    root = unclosed
    result = _integrate(root)
    assert result.returncode == 2
    assert "no esta cerrada" in result.stdout
    assert not (root / "runs" / "hooks" / "events.log").exists()


def test_a_closed_task_without_code_commit_exits_2(unclosed: Path, tmp_path: Path) -> None:
    root = unclosed
    _cli(
        root,
        "edit",
        "task",
        TASK,
        "references",
        json.dumps(["desk/atoms/atom-integrate-evidence.md"]),
        "--root",
        str(root),
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "refs")
    _git(root, "commit", "-q", "--allow-empty", "-m", f"closeout: {TASK}")
    _git(root, "rm", "-q", "-f", f"desk/tasks/{TASK}.md")
    _git(root, "commit", "-q", "--amend", "--no-edit")
    result = _integrate(root)
    assert result.returncode == 2
    assert "falta el commit de codigo en references" in result.stdout


def test_missing_integrate_field_exits_2(closed: Path, tmp_path: Path) -> None:
    root = closed
    config_path = root / "desk" / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    del config["integrate"]
    config_path.write_text(json.dumps(config), encoding="utf-8")
    result = _integrate(root)
    assert result.returncode == 2
    assert "falta el campo integrate en desk/config.json" in result.stdout


@pytest.mark.parametrize(
    "argv, env",
    [
        ([], {}),
        (["--task", TASK, "--task-from-env"], {"DESKOPS_TASK_ID": TASK}),
        (["--task-from-env"], {"DESKOPS_TASK_ID": ""}),
        (["--phase", PHASE, "--task", TASK], {}),
        (["--phase", PHASE, "--task-from-env"], {"DESKOPS_TASK_ID": TASK}),
    ],
)
def test_task_selection_errors_exit_2(closed: Path, argv: list[str], env: dict[str, str]) -> None:
    root = closed
    result = _cli(root, "integrate", *argv, "--root", ".", env=env, check=False)
    assert result.returncode == 2, result.stdout + result.stderr


def test_memory_gate_fails_the_first_step(closed: Path, tmp_path: Path) -> None:
    root = closed
    config_path = root / "desk" / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["queue_min_available_gb"] = 100000
    config_path.write_text(json.dumps(config), encoding="utf-8")
    result = _integrate(root)
    assert result.returncode == 1
    assert "fallo: memoria: " in result.stdout
    assert _remote_head(root) != _git(root, "rev-parse", "HEAD")
    assert _leftovers(root) == []


def test_push_env_reaches_the_push_commands(closed: Path, tmp_path: Path) -> None:
    root = closed
    hooks = tmp_path / "remote.git" / "hooks"
    marker = tmp_path / "marker.txt"
    hook = hooks / "pre-receive"
    hook.write_text(f'#!/bin/sh\necho "$INTEGRATE_MARK" >> {marker}\n', encoding="utf-8")
    hook.chmod(0o755)
    _configure(root, push_env={"INTEGRATE_MARK": "visible"})
    result = _integrate(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert marker.read_text(encoding="utf-8").split() == ["visible", "visible"]


def test_a_tip_already_on_the_remote_is_a_noop(closed: Path, tmp_path: Path) -> None:
    root = closed
    tip = _git(root, "rev-parse", "HEAD")
    first = _integrate(root)
    assert first.returncode == 0, first.stdout + first.stderr
    second = _integrate(root)
    assert second.returncode == 0, second.stdout + second.stderr
    assert second.stdout.strip() == f"ya integrado: {tip[:12]}"
    assert _remote_head(root) == tip
    assert _events(root)[-1].endswith(f" {TASK} integrate ya-integrado {tip[:12]}")
    assert _leftovers(root) == []


def _dangling_closeout(root: Path) -> str:
    """Amend the closeout commit so it carries a task with a dangling file reference; returns the tip."""
    other = {
        "id": "task-old",
        "title": "Old",
        "goal": "g",
        "scope": "s",
        "implementation_path": "i",
        "done_when": "d",
        "validation": ["pytest"],
        "task_type": "task.code",
    }
    _cli(root, "add", "task", "--root", str(root), json.dumps(other))
    _cli(root, "edit", "task", "task-old", "files", json.dumps(["desk/ghost-absent.md"]), "--root", str(root))
    _git(root, "add", "desk", ".sldb")
    _git(root, "commit", "-q", "--amend", "--no-edit")
    return _git(root, "rev-parse", "HEAD")


def test_tip_extends_over_later_desk_only_commits(closed: Path, tmp_path: Path) -> None:
    root = closed
    tip = _dangling_closeout(root)
    before = _remote_head(root)
    failed = _integrate(root)
    assert failed.returncode == 1 and "fallo: graph" in failed.stdout
    assert _remote_head(root) == before
    _cli(root, "edit", "task", "task-old", "files", json.dumps([]), "--root", str(root))
    _git(root, "add", "desk", ".sldb")
    _git(root, "commit", "-q", "-m", "desk: retire dangling reference")
    head = _git(root, "rev-parse", "HEAD")
    assert head != tip
    result = _integrate(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"tip extendido a {head[:12]}: solo commits de desk" in result.stdout
    assert _remote_head(root) == head


def _remote_code_commit(root: Path) -> None:
    """Another person pushes a code commit to the bare remote."""
    other = root.parent / "other"
    _git(root.parent, "clone", "-q", str(root.parent / "remote.git"), str(other))
    _write(other / "src" / "remote_code.py", "R = 1\n")
    _git(other, "add", "src/remote_code.py")
    _git(other, "commit", "-q", "-m", "remote code")
    _git(other, "push", "-q", "origin", f"HEAD:{BRANCH}")


def test_tip_extends_over_a_merge_of_the_remote_branch(closed: Path, tmp_path: Path) -> None:
    root = closed
    _dangling_closeout(root)
    _remote_code_commit(root)
    _git(root, "fetch", "-q", str(root.parent / "remote.git"), BRANCH)
    _git(root, "merge", "-q", "--no-ff", "-m", "merge remote", "FETCH_HEAD")
    _cli(root, "edit", "task", "task-old", "files", json.dumps([]), "--root", str(root))
    _git(root, "add", "desk", ".sldb")
    _git(root, "commit", "-q", "-m", "desk: retire dangling reference")
    head = _git(root, "rev-parse", "HEAD")
    result = _integrate(root, "--dry-run")
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"tip extendido a {head[:12]}: solo commits de desk" in result.stdout
    assert "fast-forward" not in result.stdout


def test_code_commit_that_is_not_fast_forward_rides_with_the_tip(closed: Path, tmp_path: Path) -> None:
    root = closed
    _dangling_closeout(root)
    code = _find(root, "feature")
    _remote_code_commit(root)
    _git(root, "fetch", "-q", str(root.parent / "remote.git"), BRANCH)
    _git(root, "merge", "-q", "--no-ff", "-m", "merge remote", "FETCH_HEAD")
    _cli(root, "edit", "task", "task-old", "files", json.dumps([]), "--root", str(root))
    _git(root, "add", "desk", ".sldb")
    _git(root, "commit", "-q", "-m", "desk: retire dangling reference")
    head = _git(root, "rev-parse", "HEAD")
    result = _integrate(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"código va con el tip: {code[:12]}" in result.stdout
    assert _remote_head(root) == head
    assert _git(root.parent / "remote.git", "merge-base", "--is-ancestor", code, head) == ""


def test_tip_stays_when_a_local_code_commit_follows_a_remote_merge(closed: Path, tmp_path: Path) -> None:
    root = closed
    _dangling_closeout(root)
    _remote_code_commit(root)
    _git(root, "fetch", "-q", str(root.parent / "remote.git"), BRANCH)
    _git(root, "merge", "-q", "--no-ff", "-m", "merge remote", "FETCH_HEAD")
    _write(root / "src" / "local_code.py", "L = 1\n")
    _git(root, "add", "src/local_code.py")
    _git(root, "commit", "-q", "-m", "local code")
    result = _integrate(root, "--dry-run")
    assert "tip extendido" not in result.stdout


def test_tip_stays_at_closeout_when_a_later_commit_touches_code(closed: Path, tmp_path: Path) -> None:
    root = closed
    tip = _dangling_closeout(root)
    _write(root / "src" / "later.py", "X = 1\n")
    _git(root, "add", "src/later.py")
    _git(root, "commit", "-q", "-m", "later code")
    result = _integrate(root)
    assert "tip extendido" not in result.stdout
    assert result.returncode == 1 and "fallo: graph" in result.stdout
    assert _remote_head(root) != tip


# --- mode pr: remote with a protected dev and a fake gh -----------------------

FAKE_GH = """#!{python}
import json, os, sys
with open(os.environ["FAKE_GH_LOG"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
if sys.argv[1:3] == ["pr", "list"]:
    print(os.environ.get("FAKE_GH_EXISTING", ""))
elif sys.argv[1:3] == ["pr", "create"]:
    print("https://example.test/org/repo/pull/7")
"""


def _pr_setup(root: Path, tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    remote = root.parent / "remote.git"
    base_commit = _find(root, "base")
    _git(remote, "update-ref", "refs/heads/dev", base_commit)
    hook = remote / "hooks" / "pre-receive"
    hook.write_text(
        '#!/bin/sh\nwhile read old new ref; do [ "$ref" = refs/heads/dev ] && { echo protected >&2; exit 1; }; '
        "done\nexit 0\n"
    )
    hook.chmod(0o755)
    _git(root, "branch", "dev", base_commit)
    _git(root, "checkout", "-q", "-B", f"task/{TASK}", BRANCH)
    _configure(root, mode="pr", branch="dev")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text(FAKE_GH.format(python=sys.executable))
    gh.chmod(0o755)
    log = tmp_path / "gh.log"
    return remote, log, {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "FAKE_GH_LOG": str(log)}


def _integrate_env(root: Path, extra: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    tmp = root.parent / "tmpdir"
    tmp.mkdir(exist_ok=True)
    return _cli(root, "integrate", "--task", TASK, "--root", ".", *args, env={"TMPDIR": str(tmp), **extra}, check=False)


def test_pr_mode_pushes_the_task_branch_and_opens_the_pr_leaving_dev_alone(closed: Path, tmp_path: Path) -> None:
    root = closed
    remote, log, env = _pr_setup(root, tmp_path)
    tip = _git(root, "rev-parse", "HEAD")
    dev_before = _git(remote, "rev-parse", "dev")
    local_dev = _git(root, "rev-parse", "dev")
    result = _integrate_env(root, env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PR: https://example.test/org/repo/pull/7" in result.stdout
    assert _git(remote, "rev-parse", f"task/{TASK}") == tip
    assert _git(remote, "rev-parse", "dev") == dev_before
    assert _git(root, "rev-parse", "dev") == local_dev
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    create = next(c for c in calls if c[:2] == ["pr", "create"])
    assert create[create.index("--base") + 1] == "dev"
    assert create[create.index("--head") + 1] == f"task/{TASK}"
    assert create[create.index("--title") + 1] == "Foo"
    assert TASK in create[create.index("--body") + 1]
    assert _leftovers(root) == []


def test_pr_mode_with_an_open_pr_only_pushes(closed: Path, tmp_path: Path) -> None:
    root = closed
    remote, log, env = _pr_setup(root, tmp_path)
    env["FAKE_GH_EXISTING"] = "https://example.test/org/repo/pull/3"
    result = _integrate_env(root, env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PR: https://example.test/org/repo/pull/3" in result.stdout
    assert not any(json.loads(line)[:2] == ["pr", "create"] for line in log.read_text().splitlines())
    assert _git(remote, "rev-parse", f"task/{TASK}") == _git(root, "rev-parse", "HEAD")


def test_pr_mode_dry_run_pushes_nothing(closed: Path, tmp_path: Path) -> None:
    root = closed
    remote, log, env = _pr_setup(root, tmp_path)
    result = _integrate_env(root, env, "--dry-run")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "dry-run: gh pr create --base dev" in result.stdout
    assert _git(remote, "branch", "--list", "task/*") == ""
    assert not log.exists()


def test_pr_mode_runs_on_the_task_worktree_and_leaves_the_main_checkout_branch_alone(
    closed: Path, tmp_path: Path
) -> None:
    root = closed
    remote, log, env = _pr_setup(root, tmp_path)
    _git(root, "checkout", "-q", BRANCH)  # the main checkout stays on its branch; task/<id> is not checked out
    tip = _git(root, "rev-parse", f"task/{TASK}")
    result = _integrate_env(root, env, "--dry-run")
    assert result.returncode == 0, result.stdout + result.stderr
    worktree = root / ".worktrees" / TASK
    assert f"modo pr: rama task/{TASK} en el worktree {worktree}" in result.stdout
    assert f"dry-run: git push origin {tip}:refs/heads/task/{TASK}" in result.stdout
    assert _git(root, "rev-parse", "--abbrev-ref", "HEAD") == BRANCH
    assert _git(worktree, "rev-parse", "--abbrev-ref", "HEAD") == f"task/{TASK}"
    assert _git(remote, "branch", "--list", "task/*") == ""


def _suite_cfg(suite: list[str], **extra: object):
    from deskops.core.config import IntegrateConfig

    return IntegrateConfig(remote_url="x", branch="main", suite=suite, **extra)


def test_suite_gets_basetemp_inside_work(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from deskops.runtime import integrate

    work = tmp_path / "work"
    copy = work / "copia"
    copy.mkdir(parents=True)
    probe = tmp_path / "probe.txt"
    cfg = _suite_cfg(["sh", "-c", f'echo "$PYTEST_ADDOPTS" > {probe}'])
    monkeypatch.setenv("PYTEST_ADDOPTS", "-p no:cacheprovider")
    integrate._run_suite(cfg, copy, tmp_path / "log.txt")
    assert probe.read_text(encoding="utf-8").strip() == f"-p no:cacheprovider --basetemp={work}/pytest"
    monkeypatch.delenv("PYTEST_ADDOPTS")
    integrate._run_suite(cfg, copy, tmp_path / "log.txt")
    assert probe.read_text(encoding="utf-8").strip() == f"--basetemp={work}/pytest"


def test_stale_integrate_dirs_are_removed_under_the_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from deskops.runtime import integrate

    tmpdir = tmp_path / "tmp"
    tmpdir.mkdir()
    monkeypatch.setenv("TMPDIR", str(tmpdir))
    monkeypatch.setattr("tempfile.tempdir", None)
    dead = subprocess.Popen(["true"])
    dead.wait()
    a = tmpdir / "deskops-integrate-a"
    a.mkdir()
    (a / "owner.pid").write_text(str(dead.pid))
    b = tmpdir / "deskops-integrate-b"
    b.mkdir()
    os.utime(b, (1, 1))
    c = tmpdir / "deskops-integrate-c"
    c.mkdir()
    (c / "owner.pid").write_text(str(os.getpid()))
    own = tmpdir / "deskops-integrate-own"
    (own / "copia").mkdir(parents=True)
    (own / "owner.pid").write_text("999999999")
    cfg = _suite_cfg(["sh", "-c", "exit 0"], tests_lock=str(tmp_path / "t.lock"), suite_timeout=60)
    integrate._run_suite(cfg, own / "copia", tmp_path / "log.txt")
    assert not a.exists() and not b.exists()
    assert c.exists() and own.exists()
    out = capsys.readouterr().out
    assert f"limpieza: {a}" in out and f"limpieza: {b}" in out


def _failed_job(root: Path, name: str, task_id: str) -> Path:
    failed = root / "runs" / "queue" / "failed"
    failed.mkdir(parents=True, exist_ok=True)
    log = root / "runs" / "queue" / "logs" / f"{name}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("fallo: suite\n", encoding="utf-8")
    job = failed / f"{name}.json"
    job.write_text(json.dumps({"id": name, "kind": "integrate", "task_id": task_id, "log": str(log)}), encoding="utf-8")
    return job


def _task_commit(root: Path, task_id: str, code: bool = False) -> str:
    if code:
        _write(root / "late.py", "X = 1\n")
        _git(root, "add", "late.py")
    _git(root, "commit", "-q", "--allow-empty", "-m", f"work {task_id}", "-m", f"Task-Id: {task_id}")
    return _git(root, "rev-parse", "HEAD")


def test_integrate_moves_failed_already_in_origin_to_done(closed: Path) -> None:
    root = closed
    sha = _task_commit(root, "task-old")  # desk-only commit: the tip extends over it and it is pushed
    job = _failed_job(root, "job-old", "task-old")
    other = _failed_job(root, "job-other", "task-other")
    result = _integrate(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert not job.exists()
    assert (root / "runs" / "queue" / "done" / "job-old.json").exists()
    assert other.exists()
    text = (root / "runs" / "queue" / "logs" / "job-old.log").read_text(encoding="utf-8")
    assert text.splitlines()[-1] == f"resuelto por integrate {TASK}: {sha} ya en origin/{BRANCH}"


def test_integrate_keeps_failed_not_in_origin(closed: Path) -> None:
    root = closed
    _task_commit(root, "task-new", code=True)  # touches code after the closeout: not pushed
    job = _failed_job(root, "job-new", "task-new")
    result = _integrate(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert job.exists()
    assert not (root / "runs" / "queue" / "done" / "job-new.json").exists()
    assert (root / "runs" / "queue" / "logs" / "job-new.log").read_text(encoding="utf-8") == "fallo: suite\n"


# --- integrate --phase: la unidad de integracion es la fase del Board ---------------------


def test_phase_dry_run_runs_one_suite_one_validation_and_one_push(closed: Path) -> None:
    root = closed
    tip = _phase_repo(root)
    before = _remote_head(root)
    suite_marker = root.parent / "suite-marker.txt"
    _configure(root, suite=["sh", "-c", f"echo suite >> {suite_marker}"])
    result = _integrate_phase(root, "--dry-run")
    assert result.returncode == 0, result.stdout + result.stderr
    assert suite_marker.read_text(encoding="utf-8").splitlines() == ["suite"]
    assert (root.parent / "fase-marker.txt").read_text(encoding="utf-8").splitlines() == ["fase"]
    pushes = [line for line in result.stdout.splitlines() if line.startswith("dry-run: git push origin")]
    assert len(pushes) == 1
    assert "commit de cierre de fase:" in result.stdout
    assert pushes[0].split()[4].split(":")[1] == BRANCH
    assert _remote_head(root) == before
    assert f" {PHASE} integrate dry-run " in _events(root)[-1]
    assert _leftovers(root) == []
    assert tip != before


def test_phase_pushes_one_closing_commit_holding_both_code_commits(closed: Path) -> None:
    root = closed
    tip = _phase_repo(root)
    suite_marker = root.parent / "suite-marker.txt"
    _configure(root, suite=["sh", "-c", f"echo suite >> {suite_marker}"])
    result = _integrate_phase(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert suite_marker.read_text(encoding="utf-8").splitlines() == ["suite"]
    head = _remote_head(root)
    assert head and head != tip
    remote = root.parent / "remote.git"
    assert _git(remote, "log", "-1", "--format=%s", head) == "phase: p1 integracion"
    assert _git(remote, "rev-parse", f"{head}^") == tip
    for code in (_find(root, "feature"), _find(root, "feature2")):
        assert _git(remote, "merge-base", "--is-ancestor", code, head) == ""
    assert result.stdout.strip().splitlines()[-1].endswith(f" {head[:12]} en {BRANCH}")
    assert _events(root)[-1].endswith(f" {PHASE} integrate ok {head[:12]}")
    assert _leftovers(root) == []


def test_phase_with_an_open_task_fails_clearly_before_any_gate(closed: Path) -> None:
    root = closed
    _phase_repo(root, close_second=False)
    before = _remote_head(root)
    suite_marker = root.parent / "suite-marker.txt"
    _configure(root, suite=["sh", "-c", f"echo suite >> {suite_marker}"])
    result = _integrate_phase(root)
    assert result.returncode == 2, result.stdout + result.stderr
    assert PHASE in result.stdout and TASK2 in result.stdout and "no esta cerrada" in result.stdout
    assert _remote_head(root) == before
    assert not suite_marker.exists()
    assert list((root.parent / "tmpdir").iterdir()) == []


def test_undeclared_phase_exits_2(closed: Path) -> None:
    root = closed
    result = _integrate_phase(root)
    assert result.returncode == 2
    assert f"la fase {PHASE} no esta declarada" in result.stdout
