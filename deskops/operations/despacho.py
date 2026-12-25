"""R7 dispatch contract: deskops prepares a run folder and reads runtime results."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import socket
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sldb.api import document_contract_hash, indexed_documents

from .. import models
from ..documents import address, create, read, resolve, update_field
from ..enrutado.decision import config_de, decidir, vendor_de
from ._comun import _config, _frontmatter, _git, _now
from .interface import OperationError, _operation, _store, _task_row

_RESULT_FIELDS = {
    "outcome": "outcome",
    "ended_at": "ended_at",
    "limits_exceeded_reason": "limits_exceeded_reason",
    "session_path": "session_path",
    "session_sha256": "session_sha256",
}
_STARTED_FIELDS = {
    "external_ref": "external_ref",
    "dispatch_confirmed_at": "dispatch_confirmed_at",
    "pane_id": "herdr_pane_id",
}


def _commit(root: Path, paths: list[str], message: str) -> str:
    if _git(root, "rev-parse", "--git-dir").returncode != 0:
        return ""
    known: list[str] = []
    for rel in dict.fromkeys(paths):
        path = root / rel
        tracked = _git(root, "ls-files", "--error-unmatch", "--", rel).returncode == 0
        if not path.exists() and not tracked:
            continue
        if path.exists():
            ignored = _git(root, "check-ignore", "-q", "--", rel).returncode == 0
            if ignored and not tracked:
                continue
        _git(root, "add", "-A", "--", rel)
        known.append(rel)
    if not known:
        return ""
    if _git(root, "diff", "--cached", "--quiet", "--", *known).returncode == 0:
        return ""
    done = _git(root, "commit", "-q", "-m", message, "--", *known)
    if done.returncode != 0:
        raise OperationError(done.stderr.strip() or done.stdout.strip() or "git commit failed")
    return _git(root, "rev-parse", "HEAD").stdout.strip()


def _agent_name(root: Path, task_row: dict[str, str], role: str) -> str:
    task_path = root / task_row["path"]
    try:
        task_id = str(read(root, address(task_row["model"], task_row["name"])).get("id") or task_row["name"])
        contract = document_contract_hash(models.TaskDoc, task_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - identity still derives from the task row
        task_id = task_row["name"]
        contract = hashlib.sha256(task_path.read_bytes()).hexdigest() if task_path.is_file() else task_id
    digest = hashlib.sha256(f"{task_id}\0{contract}\0{role}".encode()).hexdigest()[:12]
    prefix = {"executor": "deskops-e", "tester": "deskops-t", "specialist": "deskops-s"}.get(role, f"deskops-{role}")
    return f"{prefix}-{digest}"


def _resolve_role_id(root: Path, requested: str) -> str:
    """The role id: the RoleDoc's own id when one resolves, else the configured name."""
    try:
        row = resolve(root, requested)
        if row["model"] != "RoleDoc":
            return requested
        return str(read(root, address(row["model"], row["name"])).get("id") or row["name"])
    except Exception:  # noqa: BLE001 - a configured role id need not have a RoleDoc yet
        if requested.startswith("role-"):
            return requested
        return f"role-{requested}"


def _read_profile(root: Path, configured: str, kind: str) -> tuple[str, str]:
    """(profile id, kind) of the configured profile; the configured name when it has no doc."""
    try:
        row = resolve(root, configured)
        data = read(root, address(row["model"], row["name"]))
    except Exception:  # noqa: BLE001 - a configured profile need not have a doc yet
        return configured, kind
    return str(data.get("id") or row["name"]), str(data.get("kind") or kind)


def _profile_matching_kind(root: Path, kind: str) -> tuple[str, str] | None:
    """(profile id, kind) of the runtime profile matching ``kind`` (None when none does)."""
    for record in indexed_documents(_store(root)):
        if record["model"] != "RuntimeProfileDoc":
            continue
        try:
            data = read(root, address(record["model"], record["name"]))
        except Exception:  # noqa: BLE001 - an unreadable profile cannot match
            continue
        if kind in {str(data.get("kind") or ""), record["name"], str(data.get("id") or "")}:
            return str(data.get("id") or record["name"]), str(data.get("kind") or kind)
    return None


def _resolve_runtime_profile(root: Path, role_cfg: dict[str, Any], kind: str, runtime: str) -> tuple[str, str]:
    """(profile id, kind): the configured profile, else the one matching the kind."""
    configured = str(role_cfg.get("runtime_profile") or "")
    if configured:
        return _read_profile(root, configured, kind)
    match = _profile_matching_kind(root, kind)
    if match is None:
        return str(role_cfg.get("runtime_profile") or kind or runtime), kind
    return match


def _role_profile(root: Path, dispatch: dict[str, Any], role: str) -> tuple[str, str, dict[str, Any]]:
    role_cfg = dict((dispatch.get("roles") or {}).get(role) or {})
    runtime = str(dispatch.get("runtime") or "scion")
    role_id = _resolve_role_id(root, str(role_cfg.get("role") or f"role-deskops-{role}"))
    kind = str(role_cfg.get("harness") or role_cfg.get("provider") or runtime)
    profile, kind = _resolve_runtime_profile(root, role_cfg, kind, runtime)
    return role_id, profile, {**role_cfg, "_kind": kind}


def _doc_context(root: Path, selector: str) -> str:
    text = str(selector).strip()
    if not text:
        return ""
    for candidate in (text, Path(text).stem, text.removesuffix(".md")):
        try:
            row = resolve(root, candidate)
            path = root / row["path"]
            if path.is_file():
                return path.read_text(encoding="utf-8").strip()
        except Exception:  # noqa: BLE001
            pass
    if (root / text).is_file():
        return (root / text).read_text(encoding="utf-8").strip()
    return text


_PROMPT_LIST_FIELDS = (
    ("Pills", "pills"),
    ("Atoms", "atoms"),
    ("Files", "files"),
    ("References", "references"),
    ("Pointers", "pointers"),
    ("Depends on", "depends_on"),
)
_PROMPT_DOC_FIELDS = (("Pills", "pills"), ("Atoms", "atoms"))


def _task_lists(task: dict[str, Any]) -> dict[str, list[str]]:
    """The task's list fields as plain strings, read once for every prompt section."""
    return {key: [str(item) for item in (task.get(key) or [])] for _label, key in _PROMPT_LIST_FIELDS}


def _prompt(
    root: Path,
    task_row: dict[str, str],
    task: dict[str, Any],
    role: str,
    task_id: str,
    agent: str,
    run_dir: str,
    branch: str,
    worktree: str,
    role_body: str = "",
) -> str:
    lists = _task_lists(task)
    lines = [
        f"# Tarea {task_id} para {role}",
        "",
        f"Agente: {agent}",
        f"Rama: {branch}",
        f"Copia de trabajo: {worktree}",
        f"run_dir: {run_dir}",
        "",
    ]
    if role_body.strip():
        lines += ["## Rol", "", role_body.strip(), ""]
    lines += [
        "## Entrega",
        "",
        "Trabaja solo en esta tarea, commitea en tu rama los archivos que cambies, no hagas push.",
        "El cierre y el avance del ciclo de vida los decide deskops.",
        "",
        "## Tarea",
        "",
        (root / task_row["path"]).read_text(encoding="utf-8").strip(),
        "",
        "## Contexto",
        "",
    ]
    for label, key in _PROMPT_LIST_FIELDS:
        values = lists[key]
        if not values:
            continue
        lines.append(f"{label}:")
        lines.extend(f"- {item}" for item in values)
        lines.append("")
    node = str(task.get("current_node") or "")
    if node:
        lines += ["## Rito", "", _doc_context(root, node), ""]
    for label, key in _PROMPT_DOC_FIELDS:
        values = lists[key]
        if not values:
            continue
        lines += [f"## {label}", ""]
        for item in values:
            lines += [f"### {item}", "", _doc_context(root, item), ""]
    files = lists["files"]
    if files:
        lines += ["## Archivos", ""]
        for item in files:
            lines.append(f"- {item}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _validation(task: dict[str, Any], dispatch: dict[str, Any]) -> list[list[str]]:
    raw = [*(task.get("validation") or []), *(dispatch.get("quick_gates") or [])]
    result: list[list[str]] = []
    for item in raw:
        if isinstance(item, (list, tuple)):
            argv = [str(part) for part in item]
        else:
            try:
                argv = shlex.split(str(item))
            except ValueError:
                argv = str(item).split()
        if argv:
            result.append(argv)
    return result


def _limits(dispatch: dict[str, Any], role_cfg: dict[str, Any]) -> dict[str, Any]:
    defaults: dict[str, Any] = {"max_turns": 200, "max_duration": "2h"}
    for source in (dispatch.get("limits") or {}, role_cfg.get("limits") or {}, role_cfg):
        if isinstance(source, dict):
            for key in ("max_turns", "max_duration"):
                if source.get(key) is not None:
                    defaults[key] = source[key]
    return defaults


def _executor_vendor(root: Path, task_row: dict[str, str]) -> str | None:
    """The model vendor of the task's executor run (its ``-a2`` when there is one); None when unknown."""
    base = root / RUNS_DIR / f"run-{_agent_name(root, task_row, 'executor')}"
    second = base.with_name(f"{base.name}-a2")
    try:
        request = json.loads(((second if second.is_dir() else base) / "request.json").read_text(encoding="utf-8"))
        return vendor_de(request["model"]["or_id"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _model_decision(root: Path, role: str, task_row: dict[str, str], task: dict[str, Any]) -> dict[str, Any]:
    """The routed model for the request; a failure is recorded there and never stops the dispatch."""
    try:
        vendor = _executor_vendor(root, task_row) if role == "tester" else None
        return decidir(root, role, task, excluir_vendor=vendor).como_dict()
    except Exception as exc:  # noqa: BLE001 - routing informs the runtime, it does not gate it
        return {"error": str(exc) or type(exc).__name__}


def _run_row(root: Path, run: str) -> tuple[dict[str, str], dict[str, Any]]:
    selector = str(run).strip().rstrip("/")
    if selector.startswith("runs/subagents/"):
        selector = selector.removeprefix("runs/subagents/").split("/", 1)[0]
    try:
        row = resolve(root, selector)
    except LookupError as exc:
        raise OperationError(str(exc)) from exc
    if row["model"] != "RunDoc":
        raise OperationError(f"{run!r} is a {row['model']}, not a run")
    return row, read(root, address(row["model"], row["name"]))


@_operation(writes=True, cli=("dispatch", "prepare"))
def dispatch_prepare(role: str, *, task: str, root: str = ".", attempt: int = 0) -> dict[str, Any]:
    """Prepare and commit the run folder (RunDoc, prompt, request) for the runtime to launch."""
    root_path = Path(root).resolve()
    role_name = role.strip().lower()
    if role_name not in {"executor", "tester"}:
        raise OperationError(f"role must be executor or tester, got {role!r}")
    task_row = _task_row(str(root_path), task)
    task_id = task_row["name"]
    task_data = read(str(root_path), address(task_row["model"], task_row["name"]))
    done = {record["name"] for record in indexed_documents(_store(root_path)) if record["model"] == "RunDoc"}
    agent = _agent_name(root_path, task_row, role_name)
    chosen = attempt or 1
    if not attempt and f"run-{agent}" in done:
        chosen = 2
    run_id = f"run-{agent}" + ("-a2" if chosen == 2 else "")
    if chosen not in (1, 2):
        raise OperationError(f"attempt must be 1 or 2, got {chosen!r}")
    run_dir = f"runs/subagents/{run_id}"
    if (root_path / run_dir).exists():
        raise OperationError(f"{run_id} already exists; no attempts left")
    dispatch = dict(_config(root_path).get("dispatch") or {})
    role_id, profile, role_cfg = _role_profile(root_path, dispatch, role_name)
    branch = f"deskops/{agent}"
    worktree = f".worktrees/{agent}"
    request = {
        "task_id": task_id,
        "role": role_name,
        "agent": agent,
        "branch": branch,
        "worktree": worktree,
        "runtime_profile": profile,
        "validation": _validation(task_data, dispatch),
        "limits": _limits(dispatch, role_cfg),
    }
    if config_de(root_path)["enabled"]:
        request["model"] = _model_decision(root_path, role_name, task_row, task_data)
    prompt = _prompt(root_path, task_row, task_data, role_name, task_id, agent, run_dir, branch, worktree)
    now = _now()
    payload = {
        "id": run_id,
        "title": f"Run {role_name} of {task_id}",
        "summary": f"Dispatch intent for {task_id} ({role_name})",
        "task_id": task_id,
        "role_id": role_id,
        "kind": str(
            role_cfg.get("_kind")
            or role_cfg.get("harness")
            or role_cfg.get("provider")
            or dispatch.get("runtime")
            or "scion"
        ),
        "run_dir": run_dir,
        "started_at": now,
        "intent_at": now,
        "outcome": "in_progress",
        "tags": [],
    }
    folder = root_path / run_dir
    folder.mkdir(parents=True, exist_ok=True)
    create(str(root_path), "RunDoc", payload, path=f"{run_dir}/run.md", name=run_id)
    (folder / "prompt.md").write_text(prompt, encoding="utf-8")
    (folder / "request.json").write_text(json.dumps(request, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    commit = _commit(root_path, [run_dir, ".sldb/store.yaml"], f"run: {run_id}")
    return {
        "run": run_id,
        "run_id": run_id,
        "run_dir": run_dir,
        "agent": agent,
        "branch": branch,
        "worktree": worktree,
        "request": request,
        "commit": commit,
    }


@_operation(cli=("brief",))
def brief(task: str, *, role: str = "executor", root: str = ".") -> str:
    """The brief an executor gets for a task, built from the task alone and writing nothing: the
    same text dispatch prepare puts in prompt.md, without run folder, branch or commit, plus a
    Validation section with only the task's commands (for coordinators outside deskops)."""
    root_path = Path(root).resolve()
    task_row = _task_row(str(root_path), task)
    task_data = read(str(root_path), address(task_row["model"], task_row["name"]))
    text = _prompt(root_path, task_row, task_data, role.strip() or "executor", task_row["name"], "-", "-", "-", "-")
    run_lines = ("Agente: -", "Rama: -", "Copia de trabajo: -", "run_dir: -")
    lines = [line for line in text.splitlines() if line not in run_lines]
    commands = [str(item).strip() for item in task_data.get("validation") or [] if str(item).strip()]
    lines += [
        "",
        "## Validación",
        "",
        "Valida solo con estos comandos de la tarea; no agregues otras pruebas (navegador, capturas,",
        "check completo): lo pesado corre una vez en la fase final del aggregate.",
        "",
        *(f"- `{command}`" for command in commands),
    ]
    return "\n".join(lines).rstrip() + "\n"


@_operation(writes=True, cli=("dispatch", "start"))
def dispatch_start(role: str, *, task: str, root: str = ".") -> dict[str, Any]:
    """Compatibility name: prepare the dispatch request (the runtime performs the launch)."""
    return dispatch_prepare(role, task=task, root=root)


_STATUS_FILES = (("started.json", _STARTED_FIELDS), ("result.json", _RESULT_FIELDS))
_STATUS_OUTCOMES = frozenset({"in_progress", "success", "failure", "aborted"})


def _read_status_payload(folder: Path, filename: str) -> dict[str, Any] | None:
    """One runtime status file as a mapping (None when the runtime has not written it yet)."""
    path = folder / filename
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise OperationError(f"{filename} is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise OperationError(f"{filename} must contain a JSON object")
    return payload


def _mapped_status_fields(filename: str, fields: dict[str, str], payload: dict[str, Any]) -> dict[str, str]:
    """The payload's present fields under their RunDoc names; result.json outcomes are checked."""
    mapped = {}
    for source, field in fields.items():
        if source in payload and payload[source] is not None:
            value = str(payload[source])
            if filename == "result.json" and source == "outcome" and value not in _STATUS_OUTCOMES:
                raise OperationError(f"result.json has invalid outcome {value!r}")
            mapped[field] = value
    return mapped


RUN_INDEX = "runs/subagents/index.jsonl"
RUNS_DIR = "runs/subagents"
RUN_OUTCOMES = ("in_progress", "success", "failure", "aborted")


def _read_run_index(root: Path) -> list[dict[str, Any]]:
    """Every entry of ``runs/subagents/index.jsonl`` in file order ([] when absent)."""
    index = root / RUN_INDEX
    if not index.is_file():
        return []
    entries = []
    for number, line in enumerate(index.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except ValueError as exc:
            raise OperationError(f"{RUN_INDEX} line {number}: run index line does not parse: {exc}") from exc
        if not isinstance(entry, dict):
            raise OperationError(f"{RUN_INDEX} line {number}: run index entry is not an object")
        entries.append(entry)
    return entries


def _resolve_run_task(root: Path, selector: str) -> str:
    """The canonical id of the task ``selector`` names (from its file; no store needed)."""
    tasks = root / "desk" / "tasks"
    if tasks.is_dir():
        for path in sorted(tasks.glob("*.md")):
            if path.name == "Board.md":
                continue
            try:
                task_id = str(_frontmatter(path).get("id") or path.stem)
            except Exception:  # noqa: BLE001 - an unreadable neighbour file does not hide a valid task
                continue
            if selector in {path.stem, task_id}:
                return task_id
    raise OperationError(f"task not found: {selector}")


def _resolve_run_dir(root: Path, run_dir: str, task_id: str) -> Path:
    """The run evidence dir under ``runs/subagents/``, created when missing."""
    if run_dir.strip():
        resolved = Path(run_dir.strip())
        if not resolved.is_absolute():
            resolved = root / resolved
        resolved = resolved.resolve()
        if not resolved.is_relative_to((root / RUNS_DIR).resolve()):
            raise OperationError(f"run dir must live under runs/subagents/: {run_dir}")
    else:
        stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        slug = re.sub(r"[^a-z0-9]+", "-", task_id.lower()).strip("-") or "run"
        resolved = (root / RUNS_DIR / f"{stamp}-{slug}").resolve()
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


@_operation(writes=True, cli=("runs", "register"))
def runs_register(
    *,
    task: str,
    run_dir: str = "",
    run_id: str = "",
    mode: str = "external",
    host: str = "",
    outcome: str = "in_progress",
    started_at: str = "",
    root: str = ".",
) -> dict[str, Any]:
    """Append one run launched outside dispatch to runs/subagents/index.jsonl."""
    root_path = Path(root).resolve()
    if outcome not in RUN_OUTCOMES:
        raise OperationError(f"unknown outcome {outcome!r}: expected one of {', '.join(RUN_OUTCOMES)}")
    canonical_task = _resolve_run_task(root_path, task)
    resolved_dir = _resolve_run_dir(root_path, run_dir, canonical_task)
    rel_run_dir = resolved_dir.relative_to(root_path).as_posix()
    resolved_run_id = run_id.strip() or f"run-{resolved_dir.name}"
    entries = _read_run_index(root_path)
    if any(entry.get("run_id") == resolved_run_id and entry.get("run_dir") == rel_run_dir for entry in entries):
        raise OperationError(f"run already registered: {resolved_run_id} ({rel_run_dir})")
    entry: dict[str, Any] = {
        "task_id": canonical_task,
        "run_id": resolved_run_id,
        "run_dir": rel_run_dir,
        "commit": None,
        "session_sha256": None,
        "mode": mode.strip() or "external",
        "host": host.strip() or socket.gethostname(),
        "outcome": outcome,
        "started_at": started_at.strip() or _now(),
    }
    index = root_path / RUN_INDEX
    index.parent.mkdir(parents=True, exist_ok=True)
    with index.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")
    return {"run": entry}


@_operation(cli=("runs", "list"))
def runs_list(*, task: str = "", host: str = "", root: str = ".") -> dict[str, Any]:
    """List the run index of this checkout, newest first."""
    entries = _read_run_index(Path(root).resolve())
    if task.strip():
        entries = [entry for entry in entries if entry.get("task_id") == task.strip()]
    if host.strip():
        entries = [entry for entry in entries if entry.get("host") == host.strip()]
    runs = list(reversed(entries))
    return {"runs": runs, "runs_total": len(runs)}


@_operation(writes=True, cli=("dispatch", "status"))
def dispatch_status(run: str, *, root: str = ".") -> dict[str, Any]:
    """Read started.json/result.json and complete the RunDoc; without result it stays in_progress."""
    root_path = Path(root).resolve()
    row, data = _run_row(root_path, run)
    run_id = str(data.get("id") or row["name"])
    run_rel = str(data.get("run_dir") or Path(row["path"]).parent.as_posix())
    folder = root_path / run_rel
    updates: dict[str, Any] = {}
    collected = {"started.json": {}, "result.json": {}}
    for filename, fields in _STATUS_FILES:
        payload = _read_status_payload(folder, filename)
        if payload is None:
            continue
        collected[filename].update(payload)
        updates.update(_mapped_status_fields(filename, fields, payload))
    changed = {field: value for field, value in updates.items() if data.get(field) != value}
    for field, value in changed.items():
        try:
            update_field(str(root_path), address("RunDoc", row["name"]), field, value)
        except Exception as exc:  # noqa: BLE001
            raise OperationError(str(exc)) from exc
    commit = _commit(root_path, [run_rel, ".sldb/store.yaml"], f"run: {run_id}")
    updated = read(str(root_path), address("RunDoc", row["name"]))
    return {
        "run": run_id,
        "run_dir": run_rel,
        "outcome": updated.get("outcome", "in_progress"),
        "run_doc": updated,
        "started": collected["started.json"],
        "result": collected["result.json"],
        "commit": commit,
    }
