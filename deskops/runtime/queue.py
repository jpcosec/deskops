"""Host job queue: `deskops queue {add|run|list}`.

Post-hooks that run inside a container enqueue heavy jobs (full suite,
integration, push) as JSON files under ``<root>/runs/queue``; a runner on the
host takes them one at a time. A state change is an ``os.replace`` between the
state folders, so a job is always in exactly one of them.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import signal
import subprocess
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from deskops.core.config import DeskConfig
from deskops.core.doc_access import read_doc
from deskops.core.errors import UsageError
from deskops.core.models import BoardDoc, TaskDoc
from deskops.core.models.task_lifecycle import TERMINAL_STATUSES
from deskops.core.util import _now

STATES = ("pending", "running", "done", "failed")
LOCK_NAME = "run.lock"
_MEMINFO = Path("/proc/meminfo")
_PRESSURE = Path("/proc/pressure/memory")


def queue_dir(root: Path) -> Path:
    return root / "runs" / "queue"


def _ensure_dirs(queue: Path) -> None:
    for name in (*STATES, "logs"):
        (queue / name).mkdir(parents=True, exist_ok=True)


def _load_config(root: Path) -> DeskConfig:
    return DeskConfig.load(root / "desk")


def _write_job(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=False) + "\n", encoding="utf-8")


def _read_job(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _payload(path: Path, model: type[Any]) -> dict[str, Any]:
    """The document's model payload read through sldb, or {} when it is missing or unreadable."""
    if not path.is_file():
        return {}
    try:
        return read_doc(path, model)
    except Exception:  # noqa: BLE001 - a broken Board or task must not block queueing an integrate
        return {}


def _phase_task_id(ref: Any) -> str:
    """Task id of a Board phase entry: a plain id, a ``desk/tasks/<id>.md`` path or a dict naming either."""
    if isinstance(ref, dict):
        ref = ref.get("id") or ref.get("path") or ""
    text = str(ref).strip()
    if text.endswith(".md"):
        text = text[: -len(".md")]
    return text.rsplit("/", 1)[-1]


def _declared_phases(root: Path) -> list[dict[str, Any]]:
    phases = _payload(root / "desk" / "tasks" / "Board.md", BoardDoc).get("phases") or []
    return [phase for phase in phases if isinstance(phase, dict)] if isinstance(phases, list) else []


def _legacy_phase_tasks(phase: dict[str, Any]) -> list[str]:
    return [tid for tid in (_phase_task_id(ref) for ref in phase.get("tasks") or []) if tid]


def _phase_members_from_disk(root: Path, phase_id: str, legacy: list[str]) -> list[str]:
    members = list(legacy)
    tasks_dir = root / "desk" / "tasks"
    if tasks_dir.is_dir():
        for path in sorted(tasks_dir.glob("task-*.md")):
            if str(_payload(path, TaskDoc).get("phase") or "") == phase_id and path.stem not in members:
                members.append(path.stem)
    return members


def _board_phase(root: Path, task_id: str) -> tuple[str, list[str]] | None:
    """(phase id, task ids) of the phase containing ``task_id``, or None when it belongs to none.

    A task names its phase in its own `phase` field; the membership of a phase is every task
    naming it plus the legacy `Phase.tasks` declaration. Falls back to the legacy declaration
    alone when the task file is already gone (it closed) and names no phase.
    """
    own_phase = str(_payload(root / "desk" / "tasks" / f"{task_id}.md", TaskDoc).get("phase") or "")
    for phase in _declared_phases(root):
        phase_id = str(phase.get("id") or "")
        legacy = _legacy_phase_tasks(phase)
        if not phase_id or (own_phase != phase_id and task_id not in legacy):
            continue
        return phase_id, _phase_members_from_disk(root, phase_id, legacy)
    return None


def _open_phase_tasks(root: Path, task_ids: list[str], closing_task_id: str) -> list[str]:
    """Phase tasks still open besides the one closing.

    A closed task is gone from ``desk/tasks`` (the closeout removed it) and one that is still
    on disk in a terminal status is closed too; anything else on disk is open.
    """
    open_ids = []
    for task_id in task_ids:
        if task_id == closing_task_id:
            continue
        path = root / "desk" / "tasks" / f"{task_id}.md"
        if not path.is_file() or str(_payload(path, TaskDoc).get("status") or "") in TERMINAL_STATUSES:
            continue
        open_ids.append(task_id)
    return open_ids


def _pending_integrate(root: Path, phase_id: str, task_id: str) -> str | None:
    """Id of a pending or running integrate job already covering this phase (or this task), if any."""
    queue = queue_dir(root)
    for state in ("pending", "running"):
        for path in _jobs(queue, state):
            try:
                job = _read_job(path)
            except (OSError, ValueError):
                continue
            if job.get("kind") == "integrate" and (job.get("phase_id") == phase_id or job.get("task_id") == task_id):
                return str(job.get("id") or path.stem)
    return None


def enqueue(root: Path, kind: str, task_id: str | None, transition: str | None) -> str | None:
    """Enqueue a job and return its id.

    An ``integrate`` job for a task that belongs to a Board phase is a phase job: while other
    tasks of the phase are still open nothing is enqueued (``None`` is returned and said aloud),
    and once the last one closes a single job carrying ``phase_id`` is enqueued, never a second
    one while another already covers the phase. A task in no phase enqueues its integrate as before.
    """
    config = _load_config(root)
    if kind not in config.queue_jobs:
        declared = ", ".join(sorted(config.queue_jobs)) or "(none)"
        raise UsageError(f"Unknown queue job kind '{kind}'. Declared kinds: {declared}")
    task_id = (task_id or os.environ.get("DESKOPS_TASK_ID", "")).strip()
    if not task_id:
        raise UsageError("queue add needs --task or DESKOPS_TASK_ID.")
    transition = (transition if transition is not None else os.environ.get("DESKOPS_TRANSITION", "")).strip()

    queue = queue_dir(root)
    _ensure_dirs(queue)
    phase_id = ""
    if kind == "integrate":
        found = _board_phase(root, task_id)
        if found is not None and found[0]:
            phase_id, phase_tasks = found
            open_tasks = _open_phase_tasks(root, phase_tasks, task_id)
            if open_tasks:
                print(f"no encolado: integrate de la fase {phase_id}: quedan abiertas {', '.join(open_tasks)}")
                return None
            existing = _pending_integrate(root, phase_id, task_id)
            if existing is not None:
                return existing
    now = datetime.now(UTC).replace(microsecond=0)
    while True:
        job_id = f"{now.strftime('%Y%m%dT%H%M%SZ')}-{kind}-{task_id}"
        path = queue / "pending" / f"{job_id}.json"
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
        except FileExistsError:
            now = now + timedelta(seconds=1)
            continue
        os.close(fd)
        break
    job = {
        "id": job_id,
        "kind": kind,
        "task_id": task_id,
        "transition": transition,
    }
    if phase_id:
        job["phase_id"] = phase_id
    job["enqueued_at"] = now.isoformat().replace("+00:00", "Z")
    _write_job(path, job)
    return job_id


def _jobs(queue: Path, state: str) -> list[Path]:
    folder = queue / state
    return sorted(folder.glob("*.json")) if folder.is_dir() else []


def _memory_state() -> tuple[float | None, float | None]:
    """(MemAvailable in GB, memory PSI some avg60); None when unreadable."""
    available = None
    try:
        for line in _MEMINFO.read_text(encoding="utf-8").splitlines():
            if line.startswith("MemAvailable:"):
                available = int(line.split()[1]) / (1024 * 1024)
                break
    except (OSError, ValueError, IndexError):
        pass
    avg60 = None
    try:
        for line in _PRESSURE.read_text(encoding="utf-8").splitlines():
            if line.startswith("some "):
                for part in line.split()[1:]:
                    if part.startswith("avg60="):
                        avg60 = float(part.split("=", 1)[1])
    except (OSError, ValueError):
        pass
    return available, avg60


def wait_reason(config: DeskConfig) -> str | None:
    available, avg60 = _memory_state()
    if available is not None and available < config.queue_min_available_gb:
        return f"memoria disponible {available:.1f} GB < minimo {config.queue_min_available_gb} GB"
    if avg60 is not None and avg60 >= config.queue_max_psi_avg60:
        return f"presion de memoria avg60 {avg60:.2f} >= maximo {config.queue_max_psi_avg60:g}"
    return None


#: Leave an inbox note about a failed or interrupted job. Injected by the surface
#: that runs the queue (``deskops.surfaces.cli.commands.queue``), which owns the
#: message command; runtime never imports a surface (layer R6).
NotifyFailure = Callable[[Path, dict[str, Any], bool], None]


def _notify_failure(root: Path, job: dict[str, Any], *, interrupted: bool, notify: NotifyFailure | None = None) -> None:
    """Leave an inbox note with the function behind `deskops message send`, when one was injected."""
    if notify is None:
        return
    notify(root, job, interrupted)


def _recover_interrupted(root: Path, queue: Path, notify: NotifyFailure | None = None) -> None:
    for path in _jobs(queue, "running"):
        job = _read_job(path)
        job.update({"ended_at": _now(), "exit_code": None, "interrupted": True})
        _write_job(path, job)
        os.replace(path, queue / "failed" / path.name)
        _notify_failure(root, job, interrupted=True, notify=notify)


def _execute(root: Path, queue: Path, config: DeskConfig, path: Path, notify: NotifyFailure | None = None) -> str:
    """Run one pending job; "ok", "failed" or "retry" (back to pending, exit code in retry_exit_codes)."""
    running = queue / "running" / path.name
    os.replace(path, running)
    job = _read_job(running)
    spec = config.queue_jobs.get(job["kind"])
    log_path = queue / "logs" / f"{job['id']}.log"
    job["started_at"] = _now()
    job["log"] = str(log_path)
    code: int | None = None
    if spec is None:
        log_path.write_text(f"queue kind '{job['kind']}' is no longer declared in queue_jobs\n", encoding="utf-8")
        code = 127
    else:
        env = dict(os.environ)
        env.update(
            DESKOPS_ROOT=str(root),
            DESKOPS_TASK_ID=job["task_id"],
            DESKOPS_TRANSITION=job.get("transition", ""),
            DESKOPS_JOB_ID=job["id"],
            DESKOPS_JOB_KIND=job["kind"],
            DESKOPS_PHASE_ID=str(job.get("phase_id") or ""),
        )
        with log_path.open("wb") as log:
            try:
                proc = subprocess.Popen(
                    spec.run,
                    cwd=root,
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    start_new_session=True,
                )
            except OSError as exc:
                log.write(f"cannot start {spec.run}: {exc}\n".encode())
                code = 127
            else:
                try:
                    code = proc.wait(timeout=spec.timeout)
                except subprocess.TimeoutExpired:
                    with contextlib.suppress(ProcessLookupError):
                        os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                    job["timeout"] = True
                    code = None
    job["ended_at"] = _now()
    if not job.get("timeout"):
        job["exit_code"] = code
    ok = code == 0
    if spec is not None and not ok and not job.get("timeout") and code in spec.retry_exit_codes:
        for key in ("started_at", "ended_at", "exit_code", "log"):
            job.pop(key, None)
        job["attempts"] = int(job.get("attempts", 0)) + 1
        _write_job(running, job)
        os.replace(running, path)
        return f"retry:{code}"
    _write_job(running, job)
    os.replace(running, queue / ("done" if ok else "failed") / path.name)
    if not ok:
        _notify_failure(root, job, interrupted=False, notify=notify)
    return "ok" if ok else "failed"


@contextlib.contextmanager
def _try_lock(queue: Path) -> Iterator[bool]:
    with (queue / LOCK_NAME).open("a+") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def run_queue(root: Path, run_all: bool, notify_failure: NotifyFailure | None = None) -> int:
    queue = queue_dir(root)
    _ensure_dirs(queue)
    config = _load_config(root)
    with _try_lock(queue) as locked:
        if not locked:
            print("ocupado: otro queue run en curso")
            return 0
        _recover_interrupted(root, queue, notify_failure)
        waiting: set[str] = set()  # jobs left pending in this run; not retried until the next one
        while True:
            pending = [p for p in _jobs(queue, "pending") if p.stem not in waiting]
            if not pending:
                print("sin trabajos" if not waiting else "sin trabajos ejecutables: todos en espera")
                return 0
            reason = wait_reason(config)
            if reason:
                print(f"en espera: {reason}")
                return 0
            path = pending[0]
            print(f"ejecutando {path.stem}")
            outcome = _execute(root, queue, config, path, notify_failure)
            if outcome.startswith("retry:"):
                print(f"en espera: {path.stem} ocupado (exit {outcome.split(':', 1)[1]})")
                if not run_all:
                    return 0
                waiting.add(path.stem)
                continue
            if outcome == "failed":
                print(f"fallo {path.stem}")
                return 1
            print(f"listo {path.stem}")
            if not run_all:
                return 0


def _load_config_data(root: Path) -> tuple[Path, dict[str, Any]]:
    config_path = root / "desk" / "config.json"
    if not config_path.is_file():
        raise UsageError(f"No desk/config.json under {root}")
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise UsageError(f"desk/config.json is not valid JSON: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise UsageError("desk/config.json is not a JSON object")
    return config_path, data


def _queue_jobs_of(data: dict[str, Any]) -> dict[str, Any]:
    jobs = data.get("queue_jobs")
    if jobs is None:
        return {}
    if not isinstance(jobs, dict):
        raise UsageError("queue_jobs in desk/config.json is not an object")
    return jobs


def _parse_raw_value(raw_value: str) -> Any:
    try:
        return json.loads(raw_value)
    except json.JSONDecodeError:
        return raw_value


def _updated_queue_job(jobs: dict[str, Any], job: str, field: str, raw_value: str) -> tuple[dict[str, Any], Any]:
    from pydantic import ValidationError

    from deskops.core.config import QueueJob

    fields = sorted(QueueJob.model_fields)
    if field not in fields:
        raise UsageError(f"Unknown queue job field '{field}'. Valid fields: {', '.join(fields)}")
    existing = jobs.get(job)
    if existing is None:
        updated: dict[str, Any] = {}
    elif isinstance(existing, dict):
        updated = dict(existing)
    else:
        raise UsageError(f"Queue job '{job}' in desk/config.json is not an object")
    value = _parse_raw_value(raw_value)
    updated[field] = value
    try:
        QueueJob.model_validate(updated)
    except ValidationError as exc:
        first = exc.errors()[0]
        loc = ".".join(str(part) for part in first["loc"]) or field
        raise UsageError(f"Invalid value for {job}.{loc}: {first['msg']}") from exc
    return updated, value


def set_job_field(root: Path, job: str, field: str, raw_value: str) -> str:
    """Set one field of a queue_jobs entry in ``desk/config.json``; nothing else in the file changes.

    ``raw_value`` is parsed as JSON (``[3]``, ``600``, ``["sh", "-c", "x"]``) and falls back to a plain string.
    An undeclared kind is created: the resulting entry must validate as a QueueJob (so a new kind
    starts with ``run``), otherwise the file is left untouched.
    """
    config_path, data = _load_config_data(root)
    jobs = _queue_jobs_of(data)
    updated, value = _updated_queue_job(jobs, job, field, raw_value)
    jobs[job] = updated
    data["queue_jobs"] = jobs
    config_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return f"{job}.{field} = {json.dumps(value, ensure_ascii=False)}"


def list_jobs(root: Path) -> dict[str, list[dict[str, Any]]]:
    queue = queue_dir(root)
    result: dict[str, list[dict[str, Any]]] = {}
    for state in STATES:
        items = []
        for path in _jobs(queue, state):
            job = _read_job(path)
            job["state"] = state
            items.append(job)
        result[state] = items
    return result
