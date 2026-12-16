"""`deskops dispatch {start|reap}` against a fake scion executable and a throwaway desk."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]

FAKE_SCION = """#!{python}
import json, os, sys
with open(os.environ["FAKE_SCION_LOG"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
if sys.argv[1:2] == ["list"]:
    with open(os.environ["FAKE_SCION_LIST"]) as handle:
        sys.stdout.write(handle.read())
if sys.argv[1:2] == ["logs"] and os.environ.get("FAKE_SCION_LOGS_FILE"):
    with open(os.environ["FAKE_SCION_LOGS_FILE"]) as handle:
        sys.stdout.write(handle.read())
if sys.argv[1:2] == ["stop"] and sys.argv[2:3] == [os.environ.get("FAKE_SCION_FAIL_STOP")]:
    sys.exit(int(os.environ.get("FAKE_SCION_FAIL_STOP_CODE", "9")))
if sys.argv[1:2] == ["start"] and os.environ.get("FAKE_SCION_FAIL") == "start":
    sys.exit(7)
if sys.argv[1:3] == ["templates", "sync"] and os.environ.get("FAKE_SCION_FAIL") == "sync":
    sys.exit(7)
sys.exit(int(os.environ.get("FAKE_SCION_START_CODE", "0")) if sys.argv[1:2] == ["start"] else 0)
"""


class Env:
    def __init__(self, tmp_path: Path, root: Path) -> None:
        self.root = root
        self.log = tmp_path / "scion.log"
        self.listing = tmp_path / "list.json"
        self.listing.write_text("[]")
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        scion = bin_dir / "scion"
        scion.write_text(FAKE_SCION.format(python=sys.executable))
        scion.chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("DESKOPS_")}
        self.env["PATH"] = f"{bin_dir}{os.pathsep}{self.env['PATH']}"
        self.env["PYTHONPATH"] = str(ROOT) + os.pathsep + self.env.get("PYTHONPATH", "")
        self.env["FAKE_SCION_LOG"] = str(self.log)
        self.env["FAKE_SCION_LIST"] = str(self.listing)
        self.scion_tmp = tmp_path / "pytest-of-scion"
        self.env["DESKOPS_SCION_PYTEST_TMP"] = str(self.scion_tmp)

    def cli(self, *argv: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "deskops", *argv, "--root", "."],
            cwd=self.root,
            capture_output=True,
            text=True,
            env=self.env,
        )

    def calls(self) -> list[list[str]]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def agents(self, *items: dict) -> None:
        self.listing.write_text(json.dumps(list(items)))


def _role_config(role: str, **extra) -> dict:
    return {"role": role, "harness": "claude", "model_alias": "medium", "harness_auth": "oauth-token", **extra}


@pytest.fixture
def env(lifecycle_desk: Path, tmp_path: Path) -> Env:
    root = lifecycle_desk
    e = Env(tmp_path, root)
    for sub in ("src/deskops", "sldbsrc/sldb"):
        (tmp_path / sub).mkdir(parents=True)
    context = tmp_path / "context.json"
    context.write_text(
        json.dumps(
            {
                "project": "proj",
                "workspace_root": str(tmp_path),
                "desk_root": str(root),
                "source_root": str(tmp_path / "src"),
                "sldb_root": str(tmp_path / "sldbsrc"),
            }
        )
    )
    for name in ("disp-executor", "disp-tester"):
        added = e.cli(
            "add", "role", "--name", name, "--kind", "claude", "--description", f"{name}.", "--body", f"# {name}\n"
        )
        assert added.returncode == 0, added.stdout + added.stderr
    added = e.cli(
        "add",
        "runtime-profile",
        "--title",
        "Claude on Scion",
        "--kind",
        "claude",
        "--binary",
        "claude",
        "--status",
        "active",
        "--tools-flag=--allowedTools",
    )
    assert added.returncode == 0, added.stdout + added.stderr
    added = e.cli(
        "add",
        "task",
        "--title",
        "Dispatch me",
        "--goal",
        "g",
        "--scope",
        "s",
        "--validation",
        "pytest",
        "--task-type",
        "task.code",
    )
    assert added.returncode == 0, added.stdout + added.stderr
    config = {
        "project_identity": "dispatch-test",
        "queue_min_available_gb": 0,
        "queue_max_psi_avg60": 1000,
        "dispatch": {
            "project": "proj",
            "workspace": str(tmp_path),
            "templates_dir": str(tmp_path / "templates"),
            "context_file": str(context),
            "roles": {
                "executor": _role_config("role-disp-executor", env_config=str(tmp_path / "env.yaml")),
                "tester": _role_config("disp-tester"),
            },
        },
    }
    (root / "desk" / "config.json").write_text(json.dumps(config))
    subprocess.run(["git", "checkout", "-q", "-B", "main"], cwd=root, check=True)
    return e


TASK = "task-dispatch-me"


def _start_call(env: Env) -> list[str]:
    return next(c for c in env.calls() if c[0] == "start")


def test_start_executor(env: Env, tmp_path: Path) -> None:
    result = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    start = _start_call(env)
    name = start[1]
    assert name.startswith("deskops-e-")
    run_dir = f"runs/subagents/exec-{name}"
    assert result.stdout.strip() == f"agente {name} run_dir {run_dir}"
    assert env.calls()[0] == ["list", "--project", "proj", "--format", "json"]
    assert [
        "templates",
        "sync",
        str((tmp_path / "templates" / "disp-executor").resolve()),
        "--project",
        "proj",
    ] in env.calls()
    prompt_file = (env.root / run_dir / "prompt.md").resolve()
    assert start[2] == (
        f"Tu encargo esta en el archivo {prompt_file}. "
        "Lee el archivo completo antes de empezar y luego cumple el encargo que describe."
    )
    assert start[3:9] == ["--type", "disp-executor", "--project", "proj", "--workspace", str(tmp_path)]
    assert "--harness-auth" in start and "oauth-token" in start
    materialized = tmp_path / "templates" / "disp-executor" / "scion-env.yaml"
    assert materialized.is_file()
    assert start[start.index("--config") + 1] == str(materialized)
    assert start.index("--config") == start.index("--workspace") + 2
    assert "deskops.role=executor" in start and f"deskops.task_id={TASK}" in start
    assert (tmp_path / "templates" / "disp-executor" / "scion-agent.yaml").is_file()
    assert (env.root / run_dir / "run.md").is_file()
    text = prompt_file.read_text()
    assert TASK in text and "# Dispatch me" in text


def test_start_syncs_the_template_by_path_in_a_desk_with_its_own_scion(env: Env, tmp_path: Path) -> None:
    (env.root / ".scion").mkdir()
    (env.root / ".scion" / "settings.yaml").write_text("hub:\n  enabled: true\n")
    result = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    target = (tmp_path / "templates" / "disp-executor").resolve()
    assert ["templates", "sync", str(target), "--project", "proj"] in env.calls()
    assert _start_call(env)[3:5] == ["--type", "disp-executor"]


def test_start_tester_run_dir_has_testing_suffix(env: Env, tmp_path: Path) -> None:
    result = env.cli("dispatch", "start", "tester", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    start = _start_call(env)
    name = start[1]
    assert name.startswith("deskops-t-") and not name.endswith("-testing")
    run_dir = f"runs/subagents/exec-{name}-testing"
    assert result.stdout.strip() == f"agente {name} run_dir {run_dir}"
    assert start[start.index("--config") + 1] == str(tmp_path / "templates" / "disp-tester" / "scion-env.yaml")
    assert (env.root / run_dir / "prompt.md").is_file() and (env.root / run_dir / "run.md").is_file()
    assert [
        "templates",
        "sync",
        str((tmp_path / "templates" / "disp-tester").resolve()),
        "--project",
        "proj",
    ] in env.calls()
    assert (tmp_path / "templates" / "disp-tester").is_dir()


def _set_config(env: Env, **fields) -> None:
    path = env.root / "desk" / "config.json"
    data = json.loads(path.read_text())
    data.update(fields)
    path.write_text(json.dumps(data))


def test_start_launches_while_another_task_agent_is_running(env: Env) -> None:
    env.agents({"name": "other-agent", "phase": "running"}, {"name": "old", "phase": "stopped"})
    result = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert any(call[0] == "start" for call in env.calls())


def test_start_refuses_when_the_task_already_has_a_running_agent(env: Env) -> None:
    first = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert first.returncode == 0, first.stdout + first.stderr
    name = _start_call(env)[1]
    env.log.unlink()
    env.agents({"name": name, "phase": "running"})
    result = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert result.returncode == 3
    assert f"ocupado: la tarea ya tiene agente {name}" in result.stdout
    assert all(call[0] == "list" for call in env.calls())


def test_start_refuses_when_memory_is_under_the_gate(env: Env) -> None:
    _set_config(env, queue_min_available_gb=100000)
    result = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert result.returncode == 3
    assert "ocupado: memoria disponible" in result.stdout
    assert not any(call[0] == "start" for call in env.calls())


def test_attempts_then_no_more(env: Env) -> None:
    first = env.cli("dispatch", "start", "executor", "--task", TASK)
    second = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert first.returncode == 0 and second.returncode == 0
    names = [c[1] for c in env.calls() if c[0] == "start"]
    assert len(names) == 2 and names[1] == names[0] + "-a2"
    third = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert third.returncode == 5
    assert third.stdout.strip() == f"sin intentos: {TASK} executor"
    assert len([c for c in env.calls() if c[0] == "start"]) == 2


def test_start_attempt_2_not_launched_when_attempt_1_delivered(env: Env) -> None:
    config_path = env.root / "desk" / "config.json"
    config = json.loads(config_path.read_text())
    config["queue_jobs"] = {
        "dispatch-executor": {"run": ["true"], "timeout": 600, "retry_exit_codes": [3]},
        "dispatch-reap": {"run": ["true"], "timeout": 600, "retry_exit_codes": [3]},
    }
    config_path.write_text(json.dumps(config))
    first = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert first.returncode == 0, first.stdout + first.stderr
    name = _start_call(env)[1]
    (env.root / "runs" / "subagents" / f"exec-{name}" / "result-summary.md").write_text("done")
    env.log.unlink()
    result = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert result.returncode == 7, result.stdout + result.stderr
    assert "entrega hecha" in result.stdout
    assert not any(call[0] == "start" for call in env.calls())
    pending = list((env.root / "runs" / "queue" / "pending").glob("*.json"))
    assert len(pending) == 1
    job = json.loads(pending[0].read_text())
    assert job["kind"] == "dispatch-reap" and job["task_id"] == TASK
    # A second start does not launch -a2 either, nor enqueue a second reap.
    again = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert again.returncode == 7
    assert not any(call[0] == "start" for call in env.calls())
    assert len(list((env.root / "runs" / "queue" / "pending").glob("*.json"))) == 1


def test_start_returns_scion_start_exit_code(env: Env) -> None:
    env.env["FAKE_SCION_START_CODE"] = "7"
    result = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert result.returncode == 7, result.stdout + result.stderr
    assert "fallo tecnico: scion start fallo (7)" in result.stdout
    assert f"no se gasto el intento 1 de {TASK} executor: reintentable" in result.stdout


def _committed_desk(env: Env) -> str:
    _git(env.root, "add", ".sldb", "desk")
    _git(env.root, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", "desk")
    return _git(env.root, "rev-parse", "HEAD")


@pytest.mark.parametrize("failure", ["start", "sync"])
def test_a_failed_launch_does_not_spend_the_attempt(env: Env, failure: str) -> None:
    before = _committed_desk(env)
    env.env["FAKE_SCION_FAIL"] = failure
    for _ in range(3):  # twice used to leave the task without attempts
        result = env.cli("dispatch", "start", "executor", "--task", TASK)
        assert result.returncode == 7, result.stdout + result.stderr
        assert "no se gasto el intento 1" in result.stdout
    assert not list((env.root / "runs" / "subagents").glob("exec-*"))
    assert _git(env.root, "rev-parse", "HEAD") == before  # the RunDoc commit was dropped
    assert _git(env.root, "status", "--porcelain", "--", ".sldb", "runs") == ""
    assert not list((env.root / ".worktrees").glob("*")) and "deskops/" not in _git(env.root, "branch", "--list")
    env.env.pop("FAKE_SCION_FAIL")
    name = _start_executor(env)
    assert not name.endswith("-a2")  # the next launch still uses attempt 1
    assert (env.root / f"runs/subagents/exec-{name}/run.md").is_file()


def test_an_agent_left_in_error_phase_is_deleted_and_does_not_spend_the_attempt(env: Env) -> None:
    _committed_desk(env)
    identity = subprocess.run(
        [
            sys.executable,
            "-c",
            "from pathlib import Path; from deskops.runtime.scion import scion_child_identity as s; "
            f"print(s(Path('desk/tasks/{TASK}.md'), 'executor', 1)['name'])",
        ],
        cwd=env.root,
        capture_output=True,
        text=True,
        env=env.env,
        check=True,
    ).stdout.strip()
    env.agents({"name": identity, "phase": "error", "labels": {"deskops.task_id": TASK, "deskops.role": "executor"}})
    result = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert result.returncode == 6, result.stdout + result.stderr
    assert f"el agente {identity} quedo en fase error" in result.stdout
    assert ["delete", identity, "--project", "proj", "--yes"] in env.calls()
    assert not (env.root / f"runs/subagents/exec-{identity}").exists()


def test_a_failed_launch_after_another_commit_commits_the_rundoc_removal(env: Env, monkeypatch) -> None:
    """When HEAD moved past the RunDoc commit, the undo is a new commit, never a reset of foreign work."""
    from deskops.operations import DeskopsOperations
    from deskops.runtime import dispatch

    root = env.root
    _committed_desk(env)
    monkeypatch.chdir(root)
    _git(root, "config", "user.email", "a@b")
    _git(root, "config", "user.name", "A")
    real = dispatch._scion

    def fake(argv: list[str]):
        if argv[1:2] == ["start"]:
            (root / "foreign.txt").write_text("x")
            _git(root, "add", "foreign.txt")
            _git(root, "commit", "-q", "-m", "foreign")
            return subprocess.CompletedProcess(argv, 7, "", "broker no disponible")
        return real(argv)

    monkeypatch.setattr(dispatch, "_scion", fake)
    monkeypatch.setenv("PATH", env.env["PATH"])
    monkeypatch.setenv("FAKE_SCION_LOG", env.env["FAKE_SCION_LOG"])
    monkeypatch.setenv("FAKE_SCION_LIST", env.env["FAKE_SCION_LIST"])
    assert dispatch.start(root, "executor", TASK, prompt_factory=DeskopsOperations(root).task_prompt) == 7
    subjects = _git(root, "log", "-3", "--format=%s").splitlines()
    assert subjects[0].startswith("run: deskops-e-") and subjects[0].endswith("deshecho (fallo tecnico de scion)")
    assert subjects[1] == "foreign"
    assert not list((root / "runs" / "subagents").glob("exec-*"))
    assert _git(root, "status", "--porcelain", "--", ".sldb", "runs") == ""


def test_reap(env: Env) -> None:
    labels = lambda role: {"deskops.task_id": TASK, "deskops.role": role}  # noqa: E731
    summary_dir = env.root / "runs" / "subagents" / "exec-deskops-t-aaa-testing"
    summary_dir.mkdir(parents=True)
    (summary_dir / "result-summary.md").write_text("done")
    env.agents(
        {"name": "deskops-e-phase", "phase": "stopped", "activity": "idle", "labels": labels("executor")},
        {"name": "deskops-e-act", "phase": "running", "activity": "blocked", "labels": labels("executor")},
        {"name": "deskops-t-aaa", "phase": "running", "activity": "working", "labels": labels("tester")},
        {"name": "deskops-e-live", "phase": "running", "activity": "working", "labels": labels("executor")},
        {
            "name": "unrelated",
            "phase": "stopped",
            "labels": {"deskops.task_id": "task-other", "deskops.role": "executor"},
        },
    )
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 4, result.stdout + result.stderr
    assert result.stdout.splitlines() == [
        "deskops-e-phase executor phase:stopped",
        "deskops-e-act executor activity:blocked",
        "deskops-t-aaa tester result-summary",
        "deskops-e-live executor vivo",
    ]
    calls = env.calls()
    for name in ("deskops-e-phase", "deskops-e-act", "deskops-t-aaa"):
        assert ["stop", name, "--project", "proj"] in calls
        assert ["delete", name, "--project", "proj", "--yes"] in calls
    assert not any(len(c) > 1 and c[1] in ("deskops-e-live", "unrelated") for c in calls)


def test_reap_all_finished_exits_zero(env: Env) -> None:
    env.agents(
        {"name": "deskops-e-x", "phase": "stopped", "labels": {"deskops.task_id": TASK, "deskops.role": "executor"}}
    )
    assert env.cli("dispatch", "reap", "--task", TASK).returncode == 0


def test_reap_after_the_task_was_deleted(env: Env) -> None:
    (env.root / "desk" / "tasks" / f"{TASK}.md").unlink()
    env.agents(
        {"name": "deskops-e-x", "phase": "stopped", "labels": {"deskops.task_id": TASK, "deskops.role": "executor"}}
    )
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert ["delete", "deskops-e-x", "--project", "proj", "--yes"] in env.calls()


def test_reap_scion_error_continues_and_fails(env: Env) -> None:
    labels = {"deskops.task_id": TASK, "deskops.role": "executor"}
    env.env["FAKE_SCION_FAIL_STOP"] = "deskops-e-bad"
    env.agents(
        {"name": "deskops-e-bad", "phase": "stopped", "labels": labels},
        {"name": "deskops-e-ok", "phase": "stopped", "labels": labels},
    )
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode != 0
    assert result.stdout.splitlines() == ["deskops-e-bad executor error:9", "deskops-e-ok executor phase:stopped"]
    assert ["delete", "deskops-e-ok", "--project", "proj", "--yes"] in env.calls()


def test_reap_requested_stop_exit_255_is_stopped_not_failed(env: Env) -> None:
    name = _start_executor(env)
    env.log.unlink()
    env.env["FAKE_SCION_FAIL_STOP"] = name
    env.env["FAKE_SCION_FAIL_STOP_CODE"] = "255"
    env.agents(
        {
            "name": name,
            "phase": "stopped",
            "exitCode": 255,
            "crash": False,
            "labels": {"deskops.task_id": TASK, "deskops.role": "executor"},
        }
    )
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines()[0] == f"{name} executor phase:stopped"
    assert ["delete", name, "--project", "proj", "--yes"] in env.calls()
    text = (env.root / f"runs/subagents/exec-{name}/run.md").read_text()
    front_matter = yaml.safe_load(text.split("---", 2)[1])
    assert front_matter["outcome"] == "aborted"
    assert front_matter["ended_at"]


def test_reap_crash_exit_255_still_fails(env: Env) -> None:
    name = _start_executor(env)
    env.log.unlink()
    env.env["FAKE_SCION_FAIL_STOP"] = name
    env.env["FAKE_SCION_FAIL_STOP_CODE"] = "255"
    env.agents(
        {
            "name": name,
            "phase": "stopped",
            "exitCode": 255,
            "crash": True,
            "labels": {"deskops.task_id": TASK, "deskops.role": "executor"},
        }
    )
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 6, result.stdout + result.stderr
    assert result.stdout.splitlines()[0] == f"{name} executor error:255"
    assert ["delete", name, "--project", "proj", "--yes"] not in env.calls()
    text = (env.root / f"runs/subagents/exec-{name}/run.md").read_text()
    front_matter = yaml.safe_load(text.split("---", 2)[1])
    assert front_matter["outcome"] == "in_progress"


@pytest.mark.parametrize("reason", ["max_turns", "max_duration"])
def test_reap_limits_exceeded_records_and_prints_the_reason(env: Env, tmp_path: Path, reason: str) -> None:
    from deskops.runtime.dispatch import _limits_reason_from_log

    assert _limits_reason_from_log(f"noise\n[LIMITS_EXCEEDED] stopped: {reason}\n") == reason
    name = _start_executor(env)
    logs = tmp_path / "agent.log"
    logs.write_text(f"working\n[LIMITS_EXCEEDED] stopped: {reason}\n")
    env.env["FAKE_SCION_LOGS_FILE"] = str(logs)
    env.log.unlink()
    env.agents(
        {
            "name": name,
            "phase": "running",
            "activity": "limits_exceeded",
            "labels": {"deskops.task_id": TASK, "deskops.role": "executor"},
        }
    )
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines() == [
        f"{name} executor activity:limits_exceeded:{reason}",
        *result.stdout.splitlines()[1:],
    ]
    calls = env.calls()
    # the log is read before the agent (and its log) is stopped and deleted
    assert calls.index(["logs", name, "--project", "proj", "-n", "1000"]) < calls.index(
        ["stop", name, "--project", "proj"]
    )
    text = (env.root / f"runs/subagents/exec-{name}/run.md").read_text()
    front_matter = yaml.safe_load(text.split("---", 2)[1])
    assert front_matter["limits_exceeded_reason"] == reason


def test_reap_limits_exceeded_without_a_cause_in_the_log(env: Env, tmp_path: Path) -> None:
    from deskops.runtime.dispatch import _limits_reason_from_log

    assert _limits_reason_from_log("working\nno cause here\n") == ""
    assert (
        _limits_reason_from_log("[LIMITS_EXCEEDED] stopped: max_turns\n[LIMITS_EXCEEDED] stopped: max_duration\n")
        == "max_duration"
    )
    name = _start_executor(env)
    logs = tmp_path / "agent.log"
    logs.write_text("working\n")
    env.env["FAKE_SCION_LOGS_FILE"] = str(logs)
    env.agents(
        {
            "name": name,
            "phase": "running",
            "activity": "limits_exceeded",
            "labels": {"deskops.task_id": TASK, "deskops.role": "executor"},
        }
    )
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"activity:limits_exceeded:{name}" not in result.stdout
    assert f"{name} executor activity:limits_exceeded" in result.stdout.splitlines()
    text = (env.root / f"runs/subagents/exec-{name}/run.md").read_text()
    front_matter = yaml.safe_load(text.split("---", 2)[1])
    assert front_matter.get("limits_exceeded_reason") in (None, "")


def test_executor_prompt_asks_for_named_commit_with_task_id(env: Env) -> None:
    assert env.cli("dispatch", "start", "executor", "--task", TASK).returncode == 0
    name = _start_call(env)[1]
    text = (env.root / f"runs/subagents/exec-{name}/prompt.md").read_text()
    assert f"Task-Id: {TASK}" in text and "uno por uno" in text
    assert "git add -A" in text and "git stash" in text and "deskops advance task" in text
    assert "--grep" not in text


def test_tester_prompt_runs_only_touched_tests(env: Env) -> None:
    assert env.cli("dispatch", "start", "tester", "--task", TASK).returncode == 0
    name = _start_call(env)[1]
    text = (env.root / f"runs/subagents/exec-{name}-testing/prompt.md").read_text()
    assert f'git log -1 --format=%H --grep "Task-Id: {TASK}"' in text
    assert "git show --name-only" in text and "TMPDIR=/tmp" in text
    assert "PASA o FALLA" in text and "integrate en el host" in text


@pytest.mark.parametrize("role", ["executor", "tester"])
def test_only_prompt_writes_the_prompt_without_launching_anything(env: Env, role: str) -> None:
    result = env.cli("dispatch", "start", role, "--task", TASK, "--only-prompt")
    assert result.returncode == 0, result.stdout + result.stderr
    assert env.calls() == []  # ni scion list, ni templates sync, ni start
    prompts = list((env.root / "runs" / "subagents").glob("exec-*/prompt.md"))
    assert len(prompts) == 1
    text = prompts[0].read_text()
    assert TASK in text and "# Dispatch me" in text
    assert "Lifecycle gates (lo que advance exige)" in text
    assert f"Task-Id: {TASK}" in text if role == "executor" else "PASA o FALLA" in text
    assert not (prompts[0].parent / "run.md").exists()  # sin intento gastado ni RunDoc
    assert not (env.root / ".worktrees").exists()
    assert result.stdout.strip().startswith("prompt ")


def test_task_prompt_operation_returns_exactly_what_dispatch_writes(env: Env) -> None:
    from deskops.operations import DeskopsOperations

    assert env.cli("dispatch", "start", "executor", "--task", TASK, "--only-prompt").returncode == 0
    prompt_path = next((env.root / "runs" / "subagents").glob("exec-*/prompt.md"))
    name = prompt_path.parent.name.removeprefix("exec-")
    via_operation = DeskopsOperations(env.root).task_prompt("executor", TASK, name=name)
    assert via_operation == prompt_path.read_text()
    # Y el prompt de un start real es ese mismo texto mas la sección de su worktree.
    import shutil

    shutil.rmtree(prompt_path.parent)  # el dir de solo-prompt contaria como intento 1
    assert env.cli("dispatch", "start", "executor", "--task", TASK).returncode == 0
    started_text = (env.root / "runs" / "subagents" / f"exec-{name}" / "prompt.md").read_text()
    assert started_text.startswith(via_operation.split("\n## Tu worktree")[0])
    assert "## Tu worktree" in started_text


@pytest.mark.parametrize("argv", [("start", "executor"), ("start", "tester"), ("reap",)])
def test_without_dispatch_config_exits_2(env: Env, argv: tuple[str, ...]) -> None:
    (env.root / "desk" / "config.json").write_text(json.dumps({"project_identity": "x"}))
    result = env.cli("dispatch", *argv, "--task", TASK)
    assert result.returncode == 2
    assert "falta el campo dispatch en desk/config.json" in result.stdout + result.stderr
    assert env.calls() == []


@pytest.fixture
def roleless(env: Env, tmp_path: Path) -> Env:
    """A task desk without roles; its dispatch config takes them from the `env` desk."""
    import shutil

    taskdesk = tmp_path / "taskdesk"
    shutil.copytree(env.root, taskdesk, ignore=shutil.ignore_patterns("roles"))
    assert not (taskdesk / "desk" / "roles").exists()
    config = json.loads((env.root / "desk" / "config.json").read_text())
    config["project_identity"] = "taskdesk-identity"
    config["dispatch"]["roles_root"] = str(env.root)
    (taskdesk / "desk" / "config.json").write_text(json.dumps(config))
    env.root = taskdesk
    return env


def test_start_takes_roles_from_roles_root(roleless: Env, tmp_path: Path) -> None:
    result = roleless.cli("dispatch", "start", "executor", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    start = _start_call(roleless)
    name = start[1]
    run_dir = f"runs/subagents/exec-{name}"
    assert start[3:5] == ["--type", "disp-executor"]
    assert (tmp_path / "templates" / "disp-executor" / "scion-agent.yaml").is_file()
    assert "taskdesk-identity" in (tmp_path / "templates" / "disp-executor" / "agents.md").read_text()
    assert (roleless.root / run_dir / "run.md").is_file()
    assert (roleless.root / run_dir / "prompt.md").is_file()


def test_roles_root_relative_resolves_against_task_root(roleless: Env, tmp_path: Path) -> None:
    path = roleless.root / "desk" / "config.json"
    config = json.loads(path.read_text())
    config["dispatch"]["roles_root"] = "../repo"
    path.write_text(json.dumps(config))
    result = roleless.cli("dispatch", "start", "tester", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _start_call(roleless)[3:5] == ["--type", "disp-tester"]


def test_start_without_roles_root_and_without_roles_fails(roleless: Env) -> None:
    path = roleless.root / "desk" / "config.json"
    config = json.loads(path.read_text())
    del config["dispatch"]["roles_root"]
    path.write_text(json.dumps(config))
    result = roleless.cli("dispatch", "start", "executor", "--task", TASK)
    assert result.returncode != 0
    assert not any(c[0] == "start" for c in roleless.calls())


def test_reap_works_on_a_desk_without_roles(roleless: Env) -> None:
    roleless.agents(
        {"name": "deskops-e-x", "phase": "stopped", "labels": {"deskops.task_id": TASK, "deskops.role": "executor"}}
    )
    result = roleless.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert ["stop", "deskops-e-x", "--project", "proj"] in roleless.calls()


def _set_quick_gates(env: Env, gates: list[str] | None) -> None:
    path = env.root / "desk" / "config.json"
    config = json.loads(path.read_text())
    if gates is not None:
        config["dispatch"]["quick_gates"] = gates
    path.write_text(json.dumps(config))


@pytest.mark.parametrize("role", ["executor", "tester"])
def test_prompts_require_quick_gates_when_declared(env: Env, role: str) -> None:
    _set_quick_gates(env, ["bash", "tools/check.sh", "--fast"])
    assert env.cli("dispatch", "start", role, "--task", TASK).returncode == 0
    name = _start_call(env)[1]
    suffix = "-testing" if role == "tester" else ""
    text = (env.root / f"runs/subagents/exec-{name}{suffix}/prompt.md").read_text()
    assert "bash tools/check.sh --fast" in text
    assert ("rc 0 antes de commitear" if role == "executor" else "veredicto es FALLA") in text


@pytest.mark.parametrize("role", ["executor", "tester"])
def test_prompts_without_quick_gates_do_not_mention_them(env: Env, role: str) -> None:
    _set_quick_gates(env, None)
    assert env.cli("dispatch", "start", role, "--task", TASK).returncode == 0
    name = _start_call(env)[1]
    suffix = "-testing" if role == "tester" else ""
    text = (env.root / f"runs/subagents/exec-{name}{suffix}/prompt.md").read_text()
    assert "Gates rapidos" not in text


# --- worktree por ejecutor ---------------------------------------------------


def _git(cwd: Path, *argv: str) -> str:
    done = subprocess.run(["git", *argv], cwd=cwd, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def _start_executor(env: Env, task: str = TASK) -> str:
    result = env.cli("dispatch", "start", "executor", "--task", task)
    assert result.returncode == 0, result.stdout + result.stderr
    return next(c for c in reversed(env.calls()) if c[0] == "start")[1]


def _commit_in(worktree: Path, filename: str, text: str) -> str:
    (worktree / filename).write_text(text)
    _git(worktree, "add", filename)
    _git(worktree, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", f"add {filename}")
    return _git(worktree, "rev-parse", "HEAD")


def _finished(env: Env, *names: str) -> None:
    env.agents(
        *(
            {"name": n, "phase": "stopped", "labels": {"deskops.task_id": TASK, "deskops.role": "executor"}}
            for n in names
        )
    )


def test_start_executor_creates_own_worktree_and_branch(env: Env) -> None:
    name = _start_executor(env)
    worktree = env.root / ".worktrees" / name
    assert worktree.is_dir()
    assert _git(worktree, "rev-parse", "--abbrev-ref", "HEAD") == f"deskops/{name}"
    assert _git(worktree, "rev-parse", "HEAD") == _git(env.root, "rev-parse", "main")
    assert ".worktrees/" in (env.root / ".git" / "info" / "exclude").read_text().splitlines()
    assert ".worktrees" not in _git(env.root, "status", "--short")
    prompt = (env.root / f"runs/subagents/exec-{name}" / "prompt.md").read_text()
    assert f"{worktree}" in prompt and f"deskops/{name}" in prompt


def test_start_tester_has_no_worktree(env: Env) -> None:
    assert env.cli("dispatch", "start", "tester", "--task", TASK).returncode == 0
    assert not (env.root / ".worktrees").exists()


def test_start_tester_waits_while_the_executor_branch_is_not_integrated(env: Env) -> None:
    name = _start_executor(env)
    _commit_in(env.root / ".worktrees" / name, "one.txt", "1")
    _finished(env, name)
    result = env.cli("dispatch", "start", "tester", "--task", TASK)
    assert result.returncode == 3, result.stdout + result.stderr
    assert f"en espera: la rama deskops/{name} de la tarea no está integrada" in result.stdout
    assert not any(c[0] == "start" and c[1].startswith("deskops-t-") for c in env.calls())
    assert env.cli("dispatch", "reap", "--task", TASK).returncode == 0
    assert env.cli("dispatch", "start", "tester", "--task", TASK).returncode == 0


def test_start_tester_launches_when_the_executor_branch_entered_base_by_squash(env: Env) -> None:
    """ftcourier 2026-12-15: the branch's content reached base through a squash merge, so its
    commits are not ancestors of base; the tester starts anyway because nothing is left to bring."""
    name = _start_executor(env)
    worktree = env.root / ".worktrees" / name
    _commit_in(worktree, "one.txt", "1")
    _commit_in(worktree, "two.txt", "2")
    _finished(env, name)
    _git(env.root, "merge", "--squash", "-q", f"deskops/{name}")
    _git(env.root, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", "squash")
    result = env.cli("dispatch", "start", "tester", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "no está integrada" not in result.stdout


def test_start_tester_launches_when_the_executor_branch_has_no_new_commits(env: Env) -> None:
    name = _start_executor(env)
    _finished(env, name)
    assert env.cli("dispatch", "start", "tester", "--task", TASK).returncode == 0


def test_start_refuses_when_checkout_is_not_on_base_branch(env: Env) -> None:
    _git(env.root, "checkout", "-q", "-b", "other")
    result = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert result.returncode == 8 and "no en 'main'" in result.stdout
    assert not any(c[0] == "start" for c in env.calls())


def test_start_scion_failure_removes_the_worktree(env: Env) -> None:
    env.env["FAKE_SCION_START_CODE"] = "7"
    assert env.cli("dispatch", "start", "executor", "--task", TASK).returncode == 7
    assert not list((env.root / ".worktrees").glob("*"))
    assert "deskops/" not in _git(env.root, "branch", "--list")


def test_two_executors_do_not_share_tree_or_index(env: Env) -> None:
    add = env.cli(
        "add",
        "task",
        "--title",
        "Second",
        "--goal",
        "g",
        "--scope",
        "s",
        "--validation",
        "pytest",
        "--task-type",
        "task.code",
    )
    assert add.returncode == 0, add.stdout + add.stderr
    first = _start_executor(env)
    second = _start_executor(env, "task-second")
    assert first != second
    one, two = env.root / ".worktrees" / first, env.root / ".worktrees" / second
    _commit_in(one, "one.txt", "1")
    (two / "dirty.txt").write_text("x")
    assert not (two / "one.txt").exists() and not (one / "dirty.txt").exists()
    assert _git(two, "status", "--short") == "?? dirty.txt"
    assert _git(env.root, "branch", "--list", "deskops/*").count("deskops/") == 2


def test_reap_fast_forwards_commit_and_removes_worktree(env: Env) -> None:
    name = _start_executor(env)
    worktree = env.root / ".worktrees" / name
    sha = _commit_in(worktree, "one.txt", "1")
    _finished(env, name)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _git(env.root, "rev-parse", "main") == sha
    assert not worktree.exists()
    assert _git(env.root, "branch", "--list", "deskops/*") == ""


def test_reap_cherry_picks_only_the_task_commit(env: Env) -> None:
    name = _start_executor(env)
    worktree = env.root / ".worktrees" / name
    _commit_in(worktree, "mine.txt", "m")
    (env.root / "other.txt").write_text("o")
    _git(env.root, "add", "other.txt")
    _git(env.root, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", "main moved")
    _finished(env, name)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _git(env.root, "show", "--name-only", "--format=", "main") == "mine.txt"
    assert (env.root / "other.txt").is_file()
    assert not worktree.exists()


def test_reap_conflict_aborts_and_keeps_worktree(env: Env) -> None:
    name = _start_executor(env)
    worktree = env.root / ".worktrees" / name
    _commit_in(worktree, "same.txt", "mine")
    (env.root / "same.txt").write_text("theirs")
    _git(env.root, "add", "same.txt")
    _git(env.root, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", "main same")
    before = _git(env.root, "rev-parse", "main")
    _finished(env, name)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 8 and "conflicto" in result.stdout
    assert _git(env.root, "rev-parse", "main") == before
    assert worktree.is_dir() and f"deskops/{name}" in _git(env.root, "branch", "--list", "deskops/*")
    assert not (env.root / ".git" / "CHERRY_PICK_HEAD").exists()


def test_start_commits_the_rundoc_so_reap_brings_an_executor_commit_touching_the_store(env: Env) -> None:
    _git(env.root, "add", ".sldb", "desk")
    _git(env.root, "commit", "-q", "-m", "desk")
    (env.root / "unrelated.txt").write_text("dirty")  # foreign dirty work must stay uncommitted
    name = _start_executor(env)
    assert _git(env.root, "status", "--short", "--", ".sldb") == ""
    assert _git(env.root, "log", "-1", "--format=%s%n%b", "--", ".sldb").splitlines()[0] == f"run: {name}"
    assert "[skip ci]" in _git(env.root, "log", "-1", "--format=%B")
    assert _git(env.root, "status", "--short", "unrelated.txt") == "?? unrelated.txt"
    worktree = env.root / ".worktrees" / name
    # `.sldb/core/` salió de git (índice SQLite de sldb, ignorado): el archivo del store
    # que sí se versiona y que start commitea con el RunDoc es `.sldb/store.yaml`.
    index = worktree / ".sldb/store.yaml"
    index.write_text(index.read_text() + "\n# executor sync\n")
    _git(worktree, "add", ".sldb/store.yaml")
    _git(worktree, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", "sync store")
    (env.root / "main.txt").write_text("m")
    _git(env.root, "add", "main.txt")
    _git(env.root, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", "main moved")
    _finished(env, name)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "executor sync" in (env.root / ".sldb/store.yaml").read_text()
    assert not worktree.exists()


def test_start_commits_the_run_md_with_the_rundoc_and_the_store_gate_passes(env: Env) -> None:
    from deskops.runtime.integrate import _collect_paths

    _git(env.root, "add", ".sldb", "desk", "sldb", "views")
    _git(env.root, "commit", "-q", "-m", "desk")
    name = _start_executor(env)
    run_md = f"runs/subagents/exec-{name}/run.md"
    files = _git(env.root, "show", "--name-only", "--format=%s", "HEAD").splitlines()
    assert files[0] == f"run: {name}"
    # El RunDoc es el propio run.md; su registro va en `.sldb/store.yaml`, commiteado con él.
    assert run_md in files and ".sldb/store.yaml" in files
    store = yaml.safe_load(_git(env.root, "show", "HEAD:.sldb/store.yaml"))
    for path in _collect_paths(store):
        # Solo las rutas del repo deben existir en HEAD: las externas (`../` o absolutas,
        # como el enlace al store dueño que la fixture `lifecycle_desk` registra absoluto
        # para que las copias del template lo resuelvan) no se versionan en este repo.
        if not path.startswith("../") and not Path(path).is_absolute():
            _git(env.root, "cat-file", "-e", f"HEAD:{path.rstrip('/') or '.'}")


def test_reap_integrates_when_sldb_is_gitignored(env: Env) -> None:
    # `.sldb/` fuera de git: store.yaml is ignored and untracked, so committing the
    # RunDoc pathspec must skip it instead of failing with "paths are ignored" and
    # leaving the executor branch unintegrated (cherry-pick by hand).
    (env.root / ".gitignore").write_text(".sldb/\n.sldb_cache/\n")
    _git(env.root, "add", ".gitignore", "desk")
    _git(env.root, "commit", "-q", "-m", "desk sin .sldb")
    name = _start_executor(env)
    assert _git(env.root, "ls-files", ".sldb/store.yaml") == ""  # not force-versioned
    assert _git(env.root, "show", "--name-only", "--format=", "HEAD") != ""
    worktree = env.root / ".worktrees" / name
    sha = _commit_in(worktree, "mine.txt", "m")
    _finished(env, name)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _git(env.root, "rev-parse", "main") == sha
    assert (env.root / "mine.txt").is_file()
    assert not worktree.exists()


def test_reap_integrates_when_runs_subagents_is_gitignored(env: Env) -> None:
    # ftcourier 2026-11-30 (Chatbot_Infra): runs/subagents in .gitignore, so the RunDoc's run.md
    # cannot be committed; the reap skips it and still brings the executor's commits.
    (env.root / ".gitignore").write_text("runs/subagents/\n")
    _git(env.root, "add", ".gitignore", ".sldb", "desk")
    _git(env.root, "commit", "-q", "-m", "desk sin runs/subagents")
    name = _start_executor(env)
    worktree = env.root / ".worktrees" / name
    sha = _commit_in(worktree, "mine.txt", "m")
    _finished(env, name)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _git(env.root, "rev-parse", "main") == sha
    assert _git(env.root, "ls-files", "runs/subagents") == ""  # not force-versioned
    assert not worktree.exists()


def _executor_with_submodule(env: Env) -> Path:
    # ftcourier 2026-11-30: git refuses `worktree remove` for any worktree with submodules.
    shared = env.root.parent / "shared"
    shared.mkdir()
    _git(shared, "init", "-q", "-b", "main")
    (shared / "seed.txt").write_text("seed\n")
    _git(shared, "add", "seed.txt")
    _git(shared, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", "seed")
    _git(env.root, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(shared), "shared")
    _git(env.root, "add", ".sldb", "desk")
    _git(env.root, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", "desk con submódulo")
    name = _start_executor(env)
    worktree = env.root / ".worktrees" / name
    _git(worktree, "-c", "protocol.file.allow=always", "submodule", "update", "--init", "-q")
    _commit_in(worktree, "mine.txt", "m")
    _finished(env, name)
    return worktree


def test_reap_removes_a_clean_worktree_with_submodules(env: Env) -> None:
    worktree = _executor_with_submodule(env)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert not worktree.exists()


def test_reap_keeps_a_worktree_with_submodules_and_uncommitted_changes(env: Env) -> None:
    worktree = _executor_with_submodule(env)
    (worktree / "mine.txt").write_text("cambio sin commitear\n")
    env.cli("dispatch", "reap", "--task", TASK)
    assert worktree.exists()


def test_reap_names_the_files_when_local_changes_block_the_pick(env: Env) -> None:
    _git(env.root, "add", ".sldb", "desk")
    _git(env.root, "commit", "-q", "-m", "desk")
    name = _start_executor(env)
    worktree = env.root / ".worktrees" / name
    _commit_in(worktree, "shared.txt", "mine")
    (env.root / "main.txt").write_text("m")
    _git(env.root, "add", "main.txt")
    _git(env.root, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", "main moved")
    (env.root / "shared.txt").write_text("local")
    _git(env.root, "add", "shared.txt")
    _finished(env, name)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 8 and "shared.txt" in result.stdout and "commitea" in result.stdout


def test_reap_names_the_files_under_a_spanish_locale(env: Env) -> None:
    env.env.update({"LANG": "es_ES.UTF-8", "LC_ALL": "es_ES.UTF-8", "LANGUAGE": "es"})
    test_reap_names_the_files_when_local_changes_block_the_pick(env)


def test_start_untracks_a_stale_rundoc_whose_run_dir_is_missing(env: Env) -> None:
    import shutil

    name = _start_executor(env)
    _git(env.root, "worktree", "remove", "--force", str(env.root / ".worktrees" / name))
    _git(env.root, "branch", "-D", f"deskops/{name}")
    shutil.rmtree(env.root / f"runs/subagents/exec-{name}")  # RunDoc stays tracked in the store
    result = env.cli("dispatch", "start", "executor", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (env.root / f"runs/subagents/exec-{name}/run.md").is_file()
    assert [c[1] for c in env.calls() if c[0] == "start"] == [name, name]


def test_reap_brings_the_commit_made_on_top_of_a_run_commit_made_in_main(env: Env) -> None:
    name = _start_executor(env)
    worktree = env.root / ".worktrees" / name
    (env.root / "marker.txt").write_text("r")  # the 'run:' commit made in main after the branch was created
    _git(env.root, "add", "marker.txt")
    _git(env.root, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", f"run: {name}")
    _git(worktree, "merge", "--ff-only", "-q", "main")  # the executor's commit sits on top of it ...
    (worktree / "marker.txt").write_text("r2")
    _git(worktree, "add", "marker.txt")
    _git(worktree, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", "mine", "-m", "Task-Id: t")
    # ... and another main commit repeats its patch, so `--cherry-pick` would count it as already in main
    (env.root / "marker.txt").write_text("r2")
    _git(env.root, "add", "marker.txt")
    _git(env.root, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", "same patch")
    _finished(env, name)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "integrado 1 commit(s)" in result.stdout
    assert "Task-Id: t" in _git(env.root, "log", "--format=%B", "main")
    assert not worktree.exists()


def test_reap_keeps_the_branch_when_no_commit_is_counted_but_the_tip_is_not_in_main(env: Env, monkeypatch) -> None:
    from deskops.runtime import dispatch

    name = _start_executor(env)
    worktree = env.root / ".worktrees" / name
    sha = _commit_in(worktree, "mine.txt", "m")
    real = dispatch._git

    def blind(root, *args):  # a miscount: rev-list reports nothing pending
        if args[:1] == ("rev-list",) and "--count" not in args:
            return subprocess.CompletedProcess(args, 0, "", "")
        return real(root, *args)

    monkeypatch.setattr(dispatch, "_git", blind)
    code, message = dispatch._integrate_branch(env.root, name)
    assert code == 8 and f"deskops/{name}" in message and sha in message
    assert worktree.is_dir() and f"deskops/{name}" in _git(env.root, "branch", "--list", "deskops/*")


def test_reap_waits_while_the_worktree_has_uncommitted_changes(env: Env) -> None:
    name = _start_executor(env)
    worktree = env.root / ".worktrees" / name
    (worktree / "late.txt").write_text("not committed yet")
    _finished(env, name)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 3, result.stdout + result.stderr
    assert f"en espera: el worktree de {name} tiene cambios sin commitear" in result.stdout
    assert (worktree / "late.txt").read_text() == "not committed yet"
    assert f"deskops/{name}" in _git(env.root, "branch", "--list", "deskops/*")
    assert not any(c[0] == "delete" for c in env.calls())
    _git(worktree, "add", "late.txt")
    sha = _commit_in(worktree, "other.txt", "o")
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _git(env.root, "rev-parse", "main") == sha and (env.root / "late.txt").is_file()
    assert not worktree.exists()


def test_reap_waits_while_the_executor_is_alive(env: Env) -> None:
    name = _start_executor(env)
    (env.root / "runs" / "subagents" / f"exec-{name}" / "result-summary.md").write_text("done")
    env.agents(
        {
            "name": name,
            "phase": "running",
            "activity": "working",
            "labels": {"deskops.task_id": TASK, "deskops.role": "executor"},
        }
    )
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 3, result.stdout + result.stderr
    assert f"en espera: {name} sigue vivo" in result.stdout
    assert (env.root / ".worktrees" / name).is_dir()
    assert not any(c[0] in ("stop", "delete") for c in env.calls())


def test_reap_in_pr_mode_brings_commits_to_the_task_branch_not_the_base(env: Env) -> None:
    _set_config(env, integrate={"remote_url": "unused", "branch": "main", "suite": ["true"], "mode": "pr"})
    name = _start_executor(env)
    base_sha = _git(env.root, "rev-parse", "main")  # start commits the RunDoc on the base
    worktree = env.root / ".worktrees" / name
    sha = _commit_in(worktree, "one.txt", "1")
    _finished(env, name)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _git(env.root, "rev-parse", "main") == base_sha
    assert _git(env.root, "rev-parse", f"task/{TASK}") == sha
    assert _git(env.root, "rev-parse", "--abbrev-ref", "HEAD") == "main"  # the main checkout never moves
    task_tree = env.root / ".worktrees" / TASK
    assert _git(task_tree, "rev-parse", "--abbrev-ref", "HEAD") == f"task/{TASK}"
    assert (task_tree / "one.txt").is_file() and not (env.root / "one.txt").exists()
    assert f"en task/{TASK} (worktree {task_tree})" in result.stdout
    assert not worktree.exists()


def test_pr_mode_second_attempt_builds_on_the_task_branch_and_reap_fast_forwards_it(env: Env) -> None:
    _set_config(env, integrate={"remote_url": "unused", "branch": "main", "suite": ["true"], "mode": "pr"})
    first = _start_executor(env)
    _commit_in(env.root / ".worktrees" / first, "one.txt", "1")
    _finished(env, first)
    assert env.cli("dispatch", "reap", "--task", TASK).returncode == 0
    second = _start_executor(env)
    worktree = env.root / ".worktrees" / second
    assert _git(worktree, "rev-parse", "HEAD") == _git(env.root, "rev-parse", f"task/{TASK}")
    sha = _commit_in(worktree, "two.txt", "2")
    _finished(env, second)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _git(env.root, "rev-parse", f"task/{TASK}") == sha
    assert _git(env.root, "rev-parse", "--abbrev-ref", "HEAD") == "main"


def test_pr_mode_closeout_runs_in_the_task_worktree(env: Env) -> None:
    _set_config(env, integrate={"remote_url": "unused", "branch": "main", "suite": ["true"], "mode": "pr"})
    name = _start_executor(env)
    _commit_in(env.root / ".worktrees" / name, "one.txt", "1")
    _finished(env, name)
    assert env.cli("dispatch", "reap", "--task", TASK).returncode == 0
    result = env.cli("closeout", "verify", "--task", TASK)
    assert f"modo pr: closeout en el worktree {env.root / '.worktrees' / TASK}" in result.stderr
    assert _git(env.root, "rev-parse", "--abbrev-ref", "HEAD") == "main"


@pytest.mark.parametrize("role", ["executor", "tester"])
def test_prompt_sets_pytest_basetemp_in_container_tmp(env: Env, role: str) -> None:
    assert env.cli("dispatch", "start", role, "--task", TASK).returncode == 0
    name = _start_call(env)[1]
    suffix = "-testing" if role == "tester" else ""
    text = (env.root / f"runs/subagents/exec-{name}{suffix}/prompt.md").read_text()
    assert "Temporales de pytest" in text
    assert f'PYTEST_ADDOPTS="--basetemp=/tmp/pytest-{name}"' in text


def _reap_in_process(env: Env, monkeypatch, scion_tmp: Path) -> int:
    from deskops.runtime import dispatch

    for key in ("PATH", "FAKE_SCION_LOG", "FAKE_SCION_LIST"):
        monkeypatch.setenv(key, env.env[key])
    monkeypatch.setenv("DESKOPS_SCION_PYTEST_TMP", str(scion_tmp))
    return dispatch.reap(env.root, TASK)


def test_reap_cleans_scion_pytest_tmp_when_no_agent_is_alive(env: Env, monkeypatch, tmp_path: Path, capsys) -> None:
    scion_tmp = tmp_path / "pytest-of-scion"
    (scion_tmp / "pytest-0").mkdir(parents=True)
    env.agents(
        {"name": "deskops-t-x", "phase": "stopped", "labels": {"deskops.task_id": TASK, "deskops.role": "tester"}}
    )
    assert _reap_in_process(env, monkeypatch, scion_tmp) == 0
    assert not scion_tmp.exists()
    assert f"limpieza: {scion_tmp}" in capsys.readouterr().out


def test_reap_keeps_scion_pytest_tmp_while_an_agent_runs(env: Env, monkeypatch, tmp_path: Path, capsys) -> None:
    scion_tmp = tmp_path / "pytest-of-scion"
    (scion_tmp / "pytest-0").mkdir(parents=True)
    env.agents(
        {"name": "deskops-t-x", "phase": "stopped", "labels": {"deskops.task_id": TASK, "deskops.role": "tester"}},
        {
            "name": "other",
            "phase": "running",
            "activity": "working",
            "labels": {"deskops.task_id": "task-other", "deskops.role": "executor"},
        },
    )
    _reap_in_process(env, monkeypatch, scion_tmp)
    assert scion_tmp.is_dir()
    assert "limpieza" not in capsys.readouterr().out


# --- reap encola el tester tras integrar --------------------------------------


def _declare_tester_job(env: Env) -> None:
    _set_config(env, queue_jobs={"dispatch-tester": {"run": ["true"], "timeout": 60}})


def _pending_testers(env: Env) -> list[dict]:
    folder = env.root / "runs" / "queue" / "pending"
    jobs = [json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))] if folder.is_dir() else []
    return [j for j in jobs if j["kind"] == "dispatch-tester" and j["task_id"] == TASK]


def test_reap_enqueues_the_tester_after_integrating_the_executor(env: Env) -> None:
    _declare_tester_job(env)
    name = _start_executor(env)
    _commit_in(env.root / ".worktrees" / name, "one.txt", "1")
    _finished(env, name)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "encolado: dispatch-tester" in result.stdout
    assert len(_pending_testers(env)) == 1


def test_reap_does_not_duplicate_a_pending_tester(env: Env) -> None:
    _declare_tester_job(env)
    from deskops.runtime import queue

    queue.enqueue(env.root, "dispatch-tester", TASK, "execution->testing")
    name = _start_executor(env)
    _commit_in(env.root / ".worktrees" / name, "one.txt", "1")
    _finished(env, name)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "encolado" not in result.stdout
    assert len(_pending_testers(env)) == 1


def test_reap_does_not_enqueue_the_tester_when_integration_fails(env: Env) -> None:
    _declare_tester_job(env)
    name = _start_executor(env)
    _commit_in(env.root / ".worktrees" / name, "same.txt", "mine")
    (env.root / "same.txt").write_text("theirs")
    _git(env.root, "add", "same.txt")
    _git(env.root, "-c", "user.email=a@b", "-c", "user.name=A", "commit", "-q", "-m", "main same")
    _finished(env, name)
    result = env.cli("dispatch", "reap", "--task", TASK)
    assert result.returncode == 8
    assert _pending_testers(env) == []
