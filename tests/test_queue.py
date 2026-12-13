"""`deskops queue {add|run|list}` against real commands in a throwaway desk."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _cli(root: Path, *argv: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    full_env = {k: v for k, v in os.environ.items() if not k.startswith("DESKOPS_")}
    full_env.update(env or {})
    full_env["PYTHONPATH"] = str(ROOT) + os.pathsep + full_env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "deskops", *argv],
        cwd=root,
        capture_output=True,
        text=True,
        env=full_env,
    )


def _configure(root: Path, jobs: dict, **extra) -> None:
    config = {
        "project_identity": "queue-test",
        "queue_jobs": jobs,
        "queue_min_available_gb": 0,
        "queue_max_psi_avg60": 101,
        **extra,
    }
    (root / "desk" / "config.json").write_text(json.dumps(config), encoding="utf-8")


def _queue(root: Path, state: str) -> list[Path]:
    return sorted((root / "runs" / "queue" / state).glob("*.json"))


def _add(root: Path, kind: str, task: str = "task-a") -> str:
    result = _cli(root, "queue", "add", kind, "--task", task, "--transition", "t->u", "--root", ".")
    assert result.returncode == 0, result.stderr or result.stdout
    return result.stdout.strip()


def _sh(script: str, timeout: int | None = None) -> dict:
    job: dict = {"run": ["sh", "-c", script]}
    if timeout is not None:
        job["timeout"] = timeout
    return job


@pytest.fixture
def desk(lifecycle_desk: Path) -> Path:
    return lifecycle_desk


def test_add_declared_and_undeclared(desk: Path) -> None:
    _configure(desk, {"suite": _sh("true")})
    job_id = _add(desk, "suite")
    files = _queue(desk, "pending")
    assert [f.stem for f in files] == [job_id]
    data = json.loads(files[0].read_text())
    assert data["id"] == job_id and data["kind"] == "suite" and data["task_id"] == "task-a"
    assert data["transition"] == "t->u" and data["enqueued_at"]
    bad = _cli(desk, "queue", "add", "nope", "--task", "x", "--root", ".")
    assert bad.returncode == 2 and "suite" in bad.stdout + bad.stderr


def test_add_reads_environment(desk: Path) -> None:
    _configure(desk, {"suite": _sh("true")})
    env = {"DESKOPS_TASK_ID": "task-env", "DESKOPS_TRANSITION": "a->b"}
    result = _cli(desk, "queue", "add", "suite", "--root", ".", env=env)
    assert result.returncode == 0, result.stderr
    data = json.loads(_queue(desk, "pending")[0].read_text())
    assert data["task_id"] == "task-env" and data["transition"] == "a->b"
    assert _cli(desk, "queue", "add", "suite", "--root", ".").returncode == 2


def test_run_success_writes_log_with_variables(desk: Path) -> None:
    _configure(
        desk,
        {
            "suite": _sh(
                "echo hello; echo "
                '"$DESKOPS_ROOT|$DESKOPS_TASK_ID|$DESKOPS_TRANSITION|$DESKOPS_JOB_ID|$DESKOPS_JOB_KIND"; pwd'
            )
        },
    )
    job_id = _add(desk, "suite")
    result = _cli(desk, "queue", "run", "--root", ".")
    assert result.returncode == 0, result.stderr
    assert not _queue(desk, "pending") and not _queue(desk, "running")
    data = json.loads(_queue(desk, "done")[0].read_text())
    assert data["exit_code"] == 0 and data["started_at"] and data["ended_at"]
    log = Path(data["log"]).read_text()
    assert "hello" in log
    assert f"{desk.resolve()}|task-a|t->u|{job_id}|suite" in log
    assert str(desk.resolve()) in log.splitlines()[-1]


def test_run_failure_goes_to_failed_with_inbox_note(desk: Path) -> None:
    _configure(desk, {"suite": _sh("echo boom; exit 3")})
    _add(desk, "suite")
    result = _cli(desk, "queue", "run", "--root", ".")
    assert result.returncode == 1
    data = json.loads(_queue(desk, "failed")[0].read_text())
    assert data["exit_code"] == 3
    notes = list((desk / "desk" / "inbox").glob("*.md"))
    assert len(notes) == 1
    text = notes[0].read_text()
    assert data["log"] in text and "queue: " in text


def test_retry_exit_code_leaves_job_pending(desk: Path) -> None:
    _configure(desk, {"start": {**_sh("echo ocupado; exit 3"), "retry_exit_codes": [3]}})
    _add(desk, "start")
    result = _cli(desk, "queue", "run", "--all", "--root", ".")
    assert result.returncode == 0
    job_id = _queue(desk, "pending")[0].stem
    assert f"en espera: {job_id} ocupado (exit 3)" in result.stdout
    assert len(_queue(desk, "pending")) == 1
    assert json.loads(_queue(desk, "pending")[0].read_text())["attempts"] == 1
    result = _cli(desk, "queue", "run", "--all", "--root", ".")
    assert result.returncode == 0
    assert f"en espera: {job_id} ocupado (exit 3)" in result.stdout
    assert json.loads(_queue(desk, "pending")[0].read_text())["attempts"] == 2
    assert not _queue(desk, "failed") and not _queue(desk, "running")
    assert not list((desk / "desk" / "inbox").glob("*.md"))


def test_retry_job_is_skipped_and_queue_continues(desk: Path) -> None:
    _configure(
        desk,
        {
            "a": {**_sh("exit 3"), "retry_exit_codes": [3]},
            "b": _sh("exit 0"),
        },
    )
    a = _add(desk, "a", "task-1")
    _add(desk, "b", "task-2")
    _add(desk, "b", "task-3")
    result = _cli(desk, "queue", "run", "--all", "--root", ".")
    assert result.returncode == 0, result.stderr
    assert f"en espera: {a} ocupado (exit 3)" in result.stdout
    pending = _queue(desk, "pending")
    assert [p.stem for p in pending] == [a]
    assert json.loads(pending[0].read_text())["attempts"] == 1
    assert len(_queue(desk, "done")) == 2 and not _queue(desk, "failed")


def test_all_waiting_jobs_end_run_without_loop(desk: Path) -> None:
    _configure(desk, {"a": {**_sh("exit 3"), "retry_exit_codes": [3]}})
    _add(desk, "a", "task-1")
    _add(desk, "a", "task-2")
    result = _cli(desk, "queue", "run", "--all", "--root", ".")
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("en espera:") == 2
    attempts = [json.loads(p.read_text())["attempts"] for p in _queue(desk, "pending")]
    assert attempts == [1, 1]


def test_other_exit_code_still_fails_with_retry_codes(desk: Path) -> None:
    _configure(desk, {"start": {**_sh("exit 4"), "retry_exit_codes": [3]}})
    _add(desk, "start")
    result = _cli(desk, "queue", "run", "--root", ".")
    assert result.returncode == 1
    assert len(_queue(desk, "failed")) == 1 and not _queue(desk, "pending")


def test_timeout_fails_job(desk: Path) -> None:
    _configure(desk, {"slow": _sh("sleep 30", timeout=1)})
    _add(desk, "slow")
    result = _cli(desk, "queue", "run", "--root", ".")
    assert result.returncode == 1
    data = json.loads(_queue(desk, "failed")[0].read_text())
    assert data["timeout"] is True


def test_waits_when_memory_is_short(desk: Path) -> None:
    _configure(desk, {"suite": _sh("true")}, queue_min_available_gb=10**9)
    _add(desk, "suite")
    result = _cli(desk, "queue", "run", "--root", ".")
    assert result.returncode == 0
    assert "en espera" in result.stdout
    assert len(_queue(desk, "pending")) == 1 and not _queue(desk, "done")


def test_concurrent_runs_execute_once(desk: Path) -> None:
    marker = desk / "marker.txt"
    _configure(desk, {"slow": _sh(f"echo x >> {marker}; sleep 2")})
    _add(desk, "slow")
    argv = [sys.executable, "-m", "deskops", "queue", "run", "--root", "."]
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    procs = [subprocess.Popen(argv, cwd=desk, env=env, stdout=subprocess.PIPE, text=True) for _ in range(2)]
    outs = [p.communicate(timeout=60)[0] for p in procs]
    assert [p.returncode for p in procs] == [0, 0]
    assert sum("ocupado" in o for o in outs) == 1
    assert marker.read_text().count("x") == 1
    assert len(_queue(desk, "done")) == 1


def test_run_all_drains_in_order(desk: Path) -> None:
    order = desk / "order.txt"
    _configure(desk, {"a": _sh(f'echo "$DESKOPS_TASK_ID" >> {order}')})
    _add(desk, "a", "task-1")
    _add(desk, "a", "task-2")
    # distinct names even within one second
    result = _cli(desk, "queue", "run", "--all", "--root", ".")
    assert result.returncode == 0, result.stderr
    assert order.read_text().split() == ["task-1", "task-2"]
    assert len(_queue(desk, "done")) == 2 and not _queue(desk, "pending")


def test_interrupted_running_job_is_failed(desk: Path) -> None:
    _configure(desk, {"suite": _sh("true")})
    (desk / "runs" / "queue" / "running").mkdir(parents=True)
    job = {
        "id": "20260101T000000Z-suite-task-a",
        "kind": "suite",
        "task_id": "task-a",
        "transition": "",
        "enqueued_at": "2026-01-01T00:00:00Z",
    }
    (desk / "runs" / "queue" / "running" / f"{job['id']}.json").write_text(json.dumps(job))
    result = _cli(desk, "queue", "run", "--root", ".")
    assert result.returncode == 0, result.stderr
    data = json.loads(_queue(desk, "failed")[0].read_text())
    assert data["interrupted"] is True and data["exit_code"] is None
    assert not _queue(desk, "running")
    assert len(list((desk / "desk" / "inbox").glob("*.md"))) == 1


def test_list_json_has_four_states(desk: Path) -> None:
    _configure(desk, {"suite": _sh("true")})
    _add(desk, "suite")
    result = _cli(desk, "queue", "list", "--root", ".", "--format", "json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert set(data) == {"pending", "running", "done", "failed"}
    assert len(data["pending"]) == 1
    text = _cli(desk, "queue", "list", "--root", ".")
    assert text.returncode == 0 and "pending (1)" in text.stdout


PHASE_TASKS = ("task-a", "task-b", "task-c")


def _declare_phase(desk: Path, task_ids: tuple[str, ...] = PHASE_TASKS, phase_id: str = "fase-1") -> None:
    """A Board phase with its tasks still on disk (open), as before any closeout."""
    tasks = "\n".join(f"    - {task_id}" for task_id in task_ids)
    (desk / "desk" / "tasks" / "Board.md").write_text(
        "---\nid: board-001\nscope: desk\ntasks: []\npills: []\nrituals: []\ntags: []\n"
        f"phases:\n- id: {phase_id}\n  tasks:\n{tasks}\n---\n\n# Board\n",
        encoding="utf-8",
    )
    for task_id in task_ids:
        (desk / "desk" / "tasks" / f"{task_id}.md").write_text(
            f"---\nid: {task_id}\nstatus: draft\n---\n\n# {task_id}\n", encoding="utf-8"
        )


def _close(desk: Path, task_id: str) -> None:
    """What a closeout leaves behind for the queue: the task file is gone."""
    (desk / "desk" / "tasks" / f"{task_id}.md").unlink()


def test_integrate_of_a_phase_task_enqueues_only_when_the_last_task_closes(desk: Path) -> None:
    _configure(desk, {"integrate": _sh("true")})
    _declare_phase(desk)
    for task_id in PHASE_TASKS[:-1]:
        _close(desk, task_id)
        result = _cli(desk, "queue", "add", "integrate", "--task", task_id, "--root", ".")
        assert result.returncode == 0, result.stderr
        assert "no encolado" in result.stdout and "fase-1" in result.stdout
        assert not _queue(desk, "pending")
    _close(desk, PHASE_TASKS[-1])
    job_id = _add(desk, "integrate", PHASE_TASKS[-1])
    pending = _queue(desk, "pending")
    assert [f.stem for f in pending] == [job_id]
    data = json.loads(pending[0].read_text())
    assert data["kind"] == "integrate" and data["phase_id"] == "fase-1"
    assert data["task_id"] == PHASE_TASKS[-1]


def test_phase_integrate_is_not_duplicated_while_one_is_pending(desk: Path) -> None:
    _configure(desk, {"integrate": _sh("true")})
    _declare_phase(desk)
    for task_id in PHASE_TASKS:
        _close(desk, task_id)
    first = _add(desk, "integrate", PHASE_TASKS[-1])
    second = _add(desk, "integrate", PHASE_TASKS[-1])
    assert second == first
    assert len(_queue(desk, "pending")) == 1


def test_phase_integrate_job_runs_with_the_phase_id_in_its_environment(desk: Path) -> None:
    _configure(desk, {"integrate": _sh('echo "fase=$DESKOPS_PHASE_ID"')})
    _declare_phase(desk)
    for task_id in PHASE_TASKS:
        _close(desk, task_id)
    _add(desk, "integrate", PHASE_TASKS[-1])
    result = _cli(desk, "queue", "run", "--root", ".")
    assert result.returncode == 0, result.stderr
    data = json.loads(_queue(desk, "done")[0].read_text())
    assert "fase=fase-1" in Path(data["log"]).read_text()


def test_integrate_without_a_phase_enqueues_as_before(desk: Path) -> None:
    _configure(desk, {"integrate": _sh("true")})
    _declare_phase(desk)
    job_id = _add(desk, "integrate", "task-que-no-esta-en-la-fase")
    data = json.loads(_queue(desk, "pending")[0].read_text())
    assert data["id"] == job_id and "phase_id" not in data


@pytest.mark.parametrize(
    "argv", [("queue", "--help"), ("queue", "add", "--help"), ("queue", "run", "--help"), ("queue", "list", "--help")]
)
def test_help_exits_zero(desk: Path, argv: tuple[str, ...]) -> None:
    assert _cli(desk, *argv).returncode == 0
