"""Agent dispatch: `deskops dispatch {start|reap}`.

Chains the deterministic steps of launching the executor or tester of one task
(identity, prompt, start) and of collecting the finished ones (stop + delete). The runtime is
``dispatch.runtime`` in desk/config.json: ``scion`` (template, `scion start`, one container per
agent) or ``paseo`` (`paseo run` on the local daemon). Every call to scion goes through `_scion`
and every call to paseo through `_paseo`.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shlex
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deskops.config import DeskConfig, DispatchConfig
from deskops.errors import UsageError

EXIT_BUSY = 3
EXIT_ALIVE = 4
EXIT_NO_ATTEMPTS = 5
EXIT_SCION_ERROR = 6
EXIT_DELIVERED = 7
EXIT_WORKTREE = 8
WORKTREES_DIR = ".worktrees"
DONE_ACTIVITIES = ("completed", "blocked", "limits_exceeded")
LIMITS_REASONS = ("max_turns", "max_duration")  # causes named by the agent's [LIMITS_EXCEEDED] log line
FAILED_PHASES = ("error", "failed")  # an agent scion created that never got to run
REQUESTED_STOP_EXIT = 255  # exit scion reports when the container ends after a requested SIGTERM, with crash=false
CRASH_EXIT_REASONS = ("crashed", "crash")
SCION_PYTEST_TMP = "/dev/shm/pytest-of-scion"  # patchable in tests


def _scion(argv: list[str]) -> subprocess.CompletedProcess[str]:
    """The only place that runs scion."""
    return subprocess.run(argv, capture_output=True, text=True)


def _paseo(argv: list[str]) -> subprocess.CompletedProcess[str]:
    """The only place that runs paseo."""
    return subprocess.run(argv, capture_output=True, text=True, stdin=subprocess.DEVNULL)


def _dispatch_config(root: Path) -> DispatchConfig:
    config = DeskConfig.load(root / "desk")
    if config.dispatch is None:
        raise UsageError("falta el campo dispatch en desk/config.json")
    missing = config.dispatch.missing_runtime_fields()
    if missing:
        raise UsageError(
            f"dispatch con runtime {config.dispatch.runtime}: faltan {', '.join(missing)} (las de máquina van en "
            f"desk/config.local.json: deskops config set)"
        )
    return config.dispatch


def _roles_root(root: Path, cfg: DispatchConfig) -> Path:
    """Repo whose desk/roles holds the RoleDocs (default: the task root), absolute."""
    if not cfg.roles_root:
        return root
    path = Path(cfg.roles_root).expanduser()
    if not path.is_absolute():
        path = root / path
    return path.resolve()


def _task_repo(root: Path) -> str:
    config = DeskConfig.load(root / "desk")
    if "project_identity" in config.model_fields_set:
        return config.project_identity
    return root.name


def _task_path(root: Path, task_id: str) -> Path:
    path = root / "desk" / "tasks" / f"{task_id}.md"
    if not path.is_file():
        raise UsageError(f"tarea no encontrada: {task_id}")
    return path


def _list_agents(cfg: DispatchConfig) -> list[dict[str, Any]]:
    if cfg.runtime == "paseo":
        return _list_paseo_agents()
    result = _scion(["scion", "list", "--project", cfg.project, "--format", "json"])
    if result.returncode != 0:
        raise UsageError(f"scion list fallo ({result.returncode}): {result.stderr.strip()}")
    try:
        data = json.loads(result.stdout or "[]")
    except json.JSONDecodeError as exc:
        raise UsageError(f"scion list no devolvio JSON: {exc}") from exc
    if isinstance(data, dict):
        data = data.get("agents") or []
    return [item for item in data if isinstance(item, dict)]


def _list_paseo_agents() -> list[dict[str, Any]]:
    from deskops.runtime import paseo

    result = _paseo(paseo.list_argv())
    if result.returncode != 0:
        raise UsageError(f"paseo ls fallo ({result.returncode}): {(result.stderr or result.stdout).strip()}")
    try:
        data = paseo.parse_json(result.stdout or "[]")
    except ValueError as exc:
        raise UsageError(f"paseo ls no devolvio JSON: {exc}") from exc
    return [paseo.normalize(item) for item in data if isinstance(item, dict)]


def _agent_exit_code(agent: dict[str, Any]) -> int | None:
    for key in ("exitCode", "exit_code"):
        value = agent.get(key)
        if isinstance(value, bool):
            continue
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.strip().lstrip("-").isdigit():
            return int(value)
    return None


def _agent_crashed(agent: dict[str, Any]) -> bool | None:
    """True/False when scion reports a crash, None when it does not say."""
    crash = agent.get("crash")
    if isinstance(crash, bool):
        return crash
    reason = str(agent.get("exitReason") or agent.get("exit_reason") or "")
    if reason:
        return reason.lower() in CRASH_EXIT_REASONS
    return None


def _requested_stop(agent: dict[str, Any], code: int | None = None) -> bool:
    """Requested stop, not a fall: exit 255 after a SIGTERM from outside, with crash=false.

    ``code`` is a ``scion stop`` return code (reap's own stop); without it, the
    exit scion reports for the agent in ``scion list``. A reported crash
    (``crash=true`` or a crashed exit reason) keeps it a failure.
    """
    exit_code = code if code is not None else _agent_exit_code(agent)
    return exit_code == REQUESTED_STOP_EXIT and _agent_crashed(agent) is not True


def _stop_and_delete(cfg: DispatchConfig, agent: dict[str, Any]) -> tuple[str, int]:
    """Stop and delete one agent: ("", 0) or (the failing step, its code).

    A requested stop (``scion stop`` exits 255 because the container ended
    after the SIGTERM, crash=false) is not a failure: the agent is stopped,
    so the delete goes ahead.
    """
    name = str(agent.get("name"))
    if cfg.runtime == "paseo":
        from deskops.runtime import paseo

        deleted = _paseo(paseo.delete_argv(str(agent.get("id") or name)))
        return ("", 0) if deleted.returncode == 0 else ("delete", deleted.returncode)
    stopped = _scion(["scion", "stop", name, "--project", cfg.project])
    if stopped.returncode != 0 and not _requested_stop(agent, stopped.returncode):
        return "stop", stopped.returncode
    deleted = _scion(["scion", "delete", name, "--project", cfg.project, "--yes"])
    return ("", 0) if deleted.returncode == 0 else ("delete", deleted.returncode)


def _git(root: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    # Messages are parsed (e.g. "would be overwritten"), so git must not localize them.
    env = {**os.environ, "LC_ALL": "C", "LANGUAGE": ""}
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *argv],
        cwd=root,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        env=env,
    )


def _git_error(result: subprocess.CompletedProcess[str]) -> str:
    return " ".join((result.stderr.strip() or result.stdout.strip() or f"codigo {result.returncode}").split())


def _base_branch(root: Path) -> str:
    """Local branch the executor branches start from and reap integrates into."""
    integrate = DeskConfig.load(root / "desk").integrate
    return integrate.branch if integrate is not None else "main"


def _pr_mode(root: Path) -> bool:
    integrate = DeskConfig.load(root / "desk").integrate
    return integrate is not None and integrate.mode == "pr"


def task_branch(task_id: str) -> str:
    return f"task/{task_id}"


def _agent_branch(name: str) -> str:
    return f"deskops/{name}"


def _worktree_path(root: Path, name: str) -> Path:
    return root / WORKTREES_DIR / name


def _check_on_base(root: Path, base: str) -> str | None:
    """Error text when the main checkout is not on ``base``, else None.

    pr mode too: the task branch lives in its own worktree (``task_worktree_path``), never in
    the main checkout, which other sessions share.
    """
    head = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    if head.returncode != 0:
        return f"{root} no es un repo git: {_git_error(head)}"
    if head.stdout.strip() != base:
        return f"el checkout principal esta en '{head.stdout.strip()}', no en '{base}'"
    return None


def _ignore_worktrees(root: Path) -> None:
    """Add ``.worktrees/`` to the local ``info/exclude`` (not versioned) when missing."""
    located = _git(root, "rev-parse", "--git-path", "info/exclude")
    if located.returncode != 0:
        return
    exclude = Path(located.stdout.strip())
    if not exclude.is_absolute():
        exclude = root / exclude
    line = f"{WORKTREES_DIR}/"
    current = exclude.read_text(encoding="utf-8") if exclude.is_file() else ""
    if line in current.splitlines():
        return
    exclude.parent.mkdir(parents=True, exist_ok=True)
    exclude.write_text(
        current + ("" if not current or current.endswith("\n") else "\n") + line + "\n", encoding="utf-8"
    )


def _dirty_worktree_message(root: Path, name: str) -> str | None:
    """Wait message when the worktree of ``name`` holds uncommitted changes, else None."""
    path = _worktree_path(root, name)
    if not path.is_dir():
        return None
    status = _git(path, "status", "--porcelain")
    if status.returncode == 0 and status.stdout.strip():
        return f"en espera: el worktree de {name} tiene cambios sin commitear"
    return None


def _remove_worktree(root: Path, name: str) -> subprocess.CompletedProcess[str] | None:
    """Remove the worktree and branch of an agent; the failing git result, or None."""
    path = _worktree_path(root, name)
    if path.exists():
        removed = _git(root, "worktree", "remove", str(path))
        if removed.returncode != 0:
            return removed
    deleted = _git(root, "branch", "-D", _agent_branch(name))
    return deleted if deleted.returncode != 0 else None


def task_worktree_path(root: Path, task_id: str) -> Path:
    """pr mode: the worktree of ``task/<task_id>`` (``<root>/.worktrees/<task id>``)."""
    name = task_id if task_id.startswith("task-") else f"task-{task_id}"
    return root / WORKTREES_DIR / name


def _branch_exists(root: Path, branch: str) -> bool:
    return _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0


def ensure_task_worktree(root: Path, task_id: str, base: str) -> tuple[Path, str]:
    """(worktree of ``task/<id>``, error). Creates the branch from ``base`` when missing, and the worktree.

    The main checkout never changes branch: the task branch is checked out only in its worktree.
    """
    path = task_worktree_path(root, task_id)
    branch = task_branch(task_id)
    if (path / ".git").exists():
        head = _git(path, "rev-parse", "--abbrev-ref", "HEAD")
        if head.returncode != 0 or head.stdout.strip() != branch:
            return path, f"el worktree {path} no esta en {branch}"
        return path, ""
    _ignore_worktrees(root)
    if _branch_exists(root, branch):
        made = _git(root, "worktree", "add", "-q", str(path), branch)
    else:
        made = _git(root, "worktree", "add", "-q", "-b", branch, str(path), base)
    if made.returncode != 0:
        detail = _git_error(made)
        if "already" in detail:
            detail += f" (vuelve el checkout que tiene {branch} a otra rama: la rama de la tarea vive solo en {path})"
        return path, f"git worktree add {path} {branch}: {detail}"
    return path, ""


def pr_task_root(root: Path, task_id: str) -> Path:
    """Root where a task's closeout and integration run: in pr mode with a ``task/<id>`` branch, its worktree.

    Push mode, a task without that branch, or a root already on it return ``root`` unchanged.
    """
    if not _pr_mode(root):
        return root
    branch = task_branch(task_id)
    if not _branch_exists(root, branch):
        return root
    if _git(root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() == branch:
        return root
    path, problem = ensure_task_worktree(root, task_id, _base_branch(root))
    if problem:
        raise UsageError(problem)
    return path


def _task_base(root: Path, task_id: str) -> str:
    """Branch an executor starts from and is compared with: pr mode's ``task/<id>`` once it exists, else the base."""
    if _pr_mode(root) and _branch_exists(root, task_branch(task_id)):
        return task_branch(task_id)
    return _base_branch(root)


def _integrate_branch(root: Path, name: str, task_id: str = "") -> tuple[int, str]:  # noqa: C901  legada
    """Bring the commits of ``deskops/<name>`` onto the local base branch, then drop worktree and branch.

    In pr mode the target is the local branch ``task/<task id>``, created from the base and checked
    out in its own worktree (``task_worktree_path``), where the closeout is committed too; the main
    checkout stays on the base.

    Returns (0, "") when there was nothing to do or it went through, else (code, message)
    leaving worktree and branch in place.
    """
    branch = _agent_branch(name)
    if _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode != 0:
        return 0, ""
    waiting = _dirty_worktree_message(root, name)
    if waiting:
        return EXIT_BUSY, waiting
    base = _base_branch(root)
    problem = _check_on_base(root, base)
    if problem:
        return EXIT_WORKTREE, f"{problem}: no se integra {branch}"
    target_root = root
    if _pr_mode(root):
        target_root, problem = ensure_task_worktree(root, task_id, base)
        base = task_branch(task_id)
        if problem:
            return EXIT_WORKTREE, f"no se pudo preparar {base}: {problem}"
    pending = _git(root, "rev-list", "--reverse", "--no-merges", f"{base}..{branch}")
    if pending.returncode != 0:
        return EXIT_WORKTREE, f"git rev-list {base}..{branch}: {_git_error(pending)}"
    commits = pending.stdout.split()
    if not commits:
        # never drop a branch whose tip is not in base, whatever the count said
        tip = _git(root, "rev-parse", branch)
        if tip.returncode != 0:
            return EXIT_WORKTREE, f"git rev-parse {branch}: {_git_error(tip)}"
        if _git(root, "merge-base", "--is-ancestor", branch, base).returncode != 0:
            return (
                EXIT_WORKTREE,
                f"no se borra {branch}: su punta {tip.stdout.strip()} no esta en {base} y no se conto ningun commit",
            )
    if commits:
        failure = _commit_run_store(root, [name])
        if failure:
            return EXIT_WORKTREE, f"no se pudo commitear el RunDoc de {name}: {failure}"
        if _git(root, "merge-base", "--is-ancestor", base, branch).returncode == 0:
            picked = _git(target_root, "merge", "--ff-only", "-q", branch)  # keeps the executor's shas
        else:
            picked = _git(target_root, "cherry-pick", "--keep-redundant-commits", *commits)
            if picked.returncode != 0:
                _git(target_root, "cherry-pick", "--abort")
        if picked.returncode != 0:
            hint = _dirty_overwrite_hint(target_root, base, branch, _git_error(picked))
            return EXIT_WORKTREE, f"conflicto al traer {branch} a {base}: {hint}"
    failed = _remove_worktree(root, name)
    if failed is not None:
        return EXIT_WORKTREE, f"no se pudo borrar el worktree de {name}: {_git_error(failed)}"
    where = f" (worktree {target_root})" if target_root != root else ""
    return 0, f"integrado {len(commits)} commit(s) de {branch} en {base}{where}"


_STORE_RUN_PATHS = (".sldb/store.yaml",)  # `.sldb/core/` holds sldb's SQLite index: ignored by git since 2026-12-07


def _run_store_paths(root: Path, name: str) -> list[str]:
    """Store files ``record_scion_run`` touches for agent ``name`` (only the ones that exist).

    Includes the run dir's ``run.md`` (the RunDoc's tracked file), so a committed RunDoc always has it.
    """
    run_docs = [f"{_run_dir_for(name, role)}/run.md" for role in ("executor", "tester")]
    return [rel for rel in (*_STORE_RUN_PATHS, *run_docs) if (root / rel).exists()]


def _committable_store_paths(root: Path, paths: list[str]) -> list[str]:
    """``paths`` minus the ignored-and-untracked ones: a repo that keeps ``.sldb`` fuera
    de git (``.sldb/`` in .gitignore, store.yaml never tracked) must not be force-versioned
    by reap, and ``git add`` on such a path fails the whole commit ("paths are ignored"),
    leaving the run.md half-staged. Tracked files stay committable even when a pattern
    also matches them."""
    if not paths:
        return paths
    tracked = _git(root, "ls-files", "--", *paths)
    ignored = _git(root, "check-ignore", "--", *paths)
    if tracked.returncode != 0 or ignored.returncode not in (0, 1):
        return paths
    tracked_paths = set(tracked.stdout.splitlines())
    ignored_paths = set(ignored.stdout.splitlines())
    return [p for p in paths if p in tracked_paths or p not in ignored_paths]


def _commit_run_store(root: Path, names: list[str]) -> str:
    """Commit, with pathspec, the RunDoc store files and run.md of ``names`` that are still uncommitted.

    Returns "" on success or nothing to do, else the git error. Other dirty files are untouched.
    Ignored-and-untracked paths (``.sldb`` fuera de git) are skipped, not force-added.
    """
    paths: list[str] = []
    for name in names:
        paths += [p for p in _run_store_paths(root, name) if p not in paths]
    paths = _committable_store_paths(root, paths)
    if not paths:
        return ""
    dirty = _git(root, "status", "--porcelain", "--", *paths)
    if dirty.returncode != 0:
        return _git_error(dirty)
    if not dirty.stdout.strip():
        return ""
    added = _git(root, "add", "--", *paths)
    if added.returncode != 0:
        return _git_error(added)
    done = _git(root, "commit", "-q", "-m", f"run: {', '.join(names)}", "-m", "[skip ci]", "--", *paths)
    return "" if done.returncode == 0 else _git_error(done)


def _dirty_overwrite_hint(root: Path, base: str, branch: str, message: str) -> str:
    """When git refused because local changes would be overwritten, name the files and say to commit them."""
    if "sobrescrit" not in message and "overwritten" not in message:
        return message
    touched = _git(root, "diff", "--name-only", f"{base}...{branch}")
    dirty = _git(root, "status", "--porcelain", "-uno")
    changed = {line[3:].strip() for line in dirty.stdout.splitlines() if len(line) > 3}
    files = sorted(changed & set(touched.stdout.split()))
    listed = ", ".join(files) if files else "ver git status"
    return f"{message} (commitea o descarta antes estos cambios locales del checkout principal: {listed})"


def _run_dir_for(name: str, role: str) -> str:
    return f"runs/subagents/exec-{name}" + ("-testing" if role == "tester" else "")


def _quick_gates_text(role: str, quick_gates: list[str] | None, runtime: str = "scion") -> str:
    if not quick_gates:
        return ""
    command = shlex.join(quick_gates)
    python = "con el python del venv (/tmp/ws-venv en PATH)" if runtime == "scion" else "con el python del proyecto"
    if role == "executor":
        return (
            "\n## Gates rapidos del desk\n\n"
            f"Antes del commit corre, {python}:\n\n"
            f"    {command}\n\n"
            "Debe terminar con rc 0 antes de commitear; si falla, corrige y repite. "
            "Anota el comando y su rc en validation.log.\n"
        )
    return (
        "\n## Gates rapidos del desk\n\n"
        f"Antes del veredicto corre, {python}:\n\n"
        f"    {command}\n\n"
        "Si termina con rc distinto de 0 el veredicto es FALLA.\n"
    )


def _worktree_text(worktree: Path | None, root: Path) -> str:
    if worktree is None:
        return ""
    return (
        "\n## Tu worktree\n\n"
        f"Tu codigo vive en un worktree propio, en la rama `deskops/{worktree.name}`:\n\n"
        f"    {worktree}\n\n"
        "Haz `cd` ahi: edita, corre los tests y commitea ahi (git add / git commit), no en el checkout "
        f"principal {root}. Las operaciones de desk (`deskops ... --root {root}`, evidencia en "
        "runs/subagents/..., `deskops advance task`) siguen usando el checkout principal. "
        "Al terminar, reap trae tus commits a la rama principal y borra el worktree.\n"
    )


def _pytest_tmp_text(name: str, runtime: str = "scion") -> str:
    where = (
        "en el /tmp del contenedor (muere con el agente) y no en el /dev/shm del host"
        if runtime == "scion"
        else "en un directorio propio de este agente, que reap borra"
    )
    return (
        "\n## Temporales de pytest\n\n"
        f"Antes de cualquier pytest exporta, para que sus temporales caigan {where}:\n\n"
        f'    export PYTEST_ADDOPTS="--basetemp=/tmp/pytest-{name}"\n'
    )


def _paseo_role_text(role: str, task_id: str, run_dir: str, root: Path, role_body: str) -> str:
    """What a scion template's AGENTS.md says, for paseo, which has no templates: role, evidence, how to end."""
    body = role_body.strip()
    lines = [
        "# Tu rol",
        "",
        f"Eres el {'ejecutor' if role == 'executor' else 'tester'} deskops de la tarea `{task_id}`, en el repo "
        f"`{root}`. "
        "El desk, no tu memoria, guarda el estado. Una sola tarea: no toques otras ni el board, ni cierres la tarea.",
        "Los CLI son `deskops` y `sldb` (aprendelos con `--help`); nunca edites a mano un documento del desk.",
    ]
    if body:
        lines += ["", body]
    lines += [
        "",
        "## Evidencia",
        "",
        f"Tu run_dir es `{run_dir}` (en `{root}`); no inventes otro. Deja ahi:",
        "",
        f"    deskops show board Board --root {root} > {run_dir}/board.txt",
        f"    deskops show task {task_id} --root {root} > {run_dir}/task.txt",
        f"    git -C {root} status --short --branch > {run_dir}/git-status.txt",
        "",
        "mas `validation.log` (el comando exacto y su codigo de salida) y `result-summary.md` (que hiciste, que "
        "corriste, que debe revisar el supervisor).",
        "",
        "## Al terminar",
        "",
    ]
    if role == "executor":
        lines += [
            f"Con la evidencia escrita y el commit hecho, corre una vez `deskops advance task {task_id} --root "
            f"{root}`. "
            "Si queda bloqueado o un hook falla, anota el hallazgo en `result-summary.md`.",
            "Si terminas bloqueado o sin cambios, no avances la tarea: escribe el bloqueo en `result-summary.md`.",
        ]
    lines += [
        "Termina tu turno con una linea de resumen: deskops lee que terminaste cuando quedas inactivo y "
        "`result-summary.md` existe. No hagas push.",
    ]
    return "\n".join(lines) + "\n"


def _role_instructions(
    role: str,
    task_id: str,
    quick_gates: list[str] | None = None,
    worktree: Path | None = None,
    root: Path | None = None,
    name: str = "",
    runtime: str = "scion",
) -> str:
    return (
        _base_instructions(role, task_id)
        + (_pytest_tmp_text(name, runtime) if name else "")
        + _quick_gates_text(role, quick_gates, runtime)
        + (_worktree_text(worktree, root) if root is not None else "")
    )


def _base_instructions(role: str, task_id: str) -> str:
    if role == "executor":
        return (
            "## Entrega del ejecutor\n\n"
            "Al terminar, commitea solo los archivos que cambiaste para la tarea, nombrados uno por uno "
            "(los mismos que listas en result-summary.md):\n\n"
            "    git add <ruta> <ruta> ...\n"
            f'    git commit -m "<resumen>" -m "Task-Id: {task_id}"\n\n'
            "Nunca uses `git add -A`, `git add -u` sobre todo el arbol ni `git stash`: puede haber trabajo "
            "ajeno sin commitear. No hagas push. Recien despues ejecuta `deskops advance task`.\n"
        )
    if role == "tester":
        return (
            "## Como probar (tester)\n\n"
            "Ubica el trabajo del ejecutor:\n\n"
            f'    git log -1 --format=%H --grep "Task-Id: {task_id}"   # commit del ejecutor\n'
            "    git show --name-only <commit>                           # sus archivos\n\n"
            "Los tests a correr son los archivos tests/*.py de ese commit, mas tests/test_<modulo>.py "
            "cuando exista para cada modulo de codigo tocado; de a uno, con `TMPDIR=/tmp python -m pytest -q "
            "<archivo>`. "
            "No corras la suite completa: la corre integrate en el host.\n\n"
            "Escribe result-summary.md con el veredicto PASA o FALLA en la primera linea.\n\n"
            "Si el veredicto es PASA, toma `task_hands_to_closeout` antes de entregar: corre una vez\n"
            "`deskops advance task` desde `ritual-testing` (la tarea queda en `ritual-closeout`, lista para\n"
            "el cierre) y anotalo en result-summary.md. Si es FALLA, no avances la tarea. `closeout commit`\n"
            "evalua `task_completes` desde el nodo real y rechaza una tarea que no tomo esa arista.\n"
        )
    return ""


def _unintegrated_executor_branch(root: Path, task_path: Path) -> str | None:
    """Branch of an executor of the task (attempts 1 and 2) with commits not on the base branch."""
    from deskops.runtime.scion import scion_child_identity

    base = _task_base(root, task_path.stem)
    for attempt in (1, 2):
        branch = _agent_branch(scion_child_identity(task_path, "executor", attempt)["name"])
        if _git(root, "rev-parse", "--verify", "-q", f"refs/heads/{branch}").returncode != 0:
            continue
        ahead = _git(root, "rev-list", "--count", f"{base}..{branch}")
        if ahead.returncode == 0 and ahead.stdout.strip() not in ("", "0"):
            return branch
    return None


def start(root: Path, role: str, task_id: str) -> int:  # noqa: C901  funcion legada compleja
    from deskops.cli.main import main as deskops_main
    from deskops.runtime.scion import (
        find_role_doc,
        load_scion_context,
        materialize_scion_template,
        record_scion_run,
        scion_child_identity,
        scion_start_argv,
    )

    cfg = _dispatch_config(root)
    role_cfg = getattr(cfg.roles, role)
    task_path = _task_path(root, task_id)

    from deskops.queue import wait_reason

    reason = wait_reason(DeskConfig.load(root / "desk"))
    if reason:
        print(f"ocupado: {reason}")
        return EXIT_BUSY

    identity = scion_child_identity(task_path, role, 1)
    for agent in _list_agents(cfg):
        if agent.get("phase") == "running" and str(agent.get("name", "")).startswith(identity["name"]):
            print(f"ocupado: la tarea ya tiene agente {agent.get('name')}")
            return EXIT_BUSY

    if role == "tester":
        pending = _unintegrated_executor_branch(root, task_path)
        if pending:
            print(f"en espera: la rama {pending} de la tarea no está integrada")
            return EXIT_BUSY

    run_dir = _run_dir_for(identity["name"], role)
    if (root / run_dir).exists():
        if (root / run_dir / "result-summary.md").exists():
            return _delivered(root, task_id, role, identity["name"])
        identity = scion_child_identity(task_path, role, 2)
        run_dir = _run_dir_for(identity["name"], role)
        if (root / run_dir).exists():
            if (root / run_dir / "result-summary.md").exists():
                return _delivered(root, task_id, role, identity["name"])
            print(f"sin intentos: {task_id} {role}")
            return EXIT_NO_ATTEMPTS
    name = identity["name"]

    worktree: Path | None = None
    if role == "executor":
        base = _base_branch(root)
        problem = _check_on_base(root, base)
        if problem:
            print(f"worktree: {problem}; no se lanza")
            return EXIT_WORKTREE
        base = _task_base(root, task_id)  # pr mode: a second attempt builds on task/<id>
        worktree = _worktree_path(root, name)

    roles_root = _roles_root(root, cfg)
    role_path, role_doc = find_role_doc(roles_root, role_cfg.role)
    role_name = str(role_doc["name"])
    paseo_mode = cfg.runtime == "paseo"
    target = Path()
    if not paseo_mode:
        context = load_scion_context(Path(cfg.context_file).expanduser())
        target = Path(cfg.templates_dir).expanduser() / role_name
        materialize_scion_template(
            roles_root,
            role_cfg.role,
            task_repo=_task_repo(root),
            harness=role_cfg.harness,
            out_dir=target,
            model_alias=role_cfg.model_alias,
            mode=role,
            context=context,
            harness_auth=role_cfg.harness_auth,
        )
    # A RunDoc left tracked by another session whose run_dir is gone is stale: untrack it
    # so the new run can track the same identity (a RunDoc with its run_dir counts as an attempt).
    from deskops import doc_access
    from deskops.runtime.scion import _slug

    doc_access.untrack_doc(root, f"run-{_slug(name)}")
    # Store files with no local change before the run: an undone launch puts them back as they were.
    clean_store = [
        rel
        for rel in _STORE_RUN_PATHS
        if (root / rel).exists() and not _git(root, "status", "--porcelain", "--", rel).stdout.strip()
    ]
    try:
        record_scion_run(
            root,
            task_id=task_id,
            role_id=str(role_doc["id"]),
            kind=role_cfg.provider if paseo_mode else role_cfg.harness,
            agent_slug=name,
            run_dir=run_dir,
            attempt=int(identity["attempt"]),
        )
    except Exception:
        leftover = root / run_dir
        if leftover.is_dir() and not any(leftover.iterdir()):
            leftover.rmdir()
        raise
    head_before = _git(root, "rev-parse", "HEAD").stdout.strip()
    failure = _commit_run_store(root, [name])
    if failure:
        print(f"aviso: no se pudo commitear el RunDoc de {name}: {failure}")
    head_after = _git(root, "rev-parse", "HEAD").stdout.strip()
    run_commit = head_after if head_after and head_after != head_before else ""

    def technical_failure(message: str, code: int) -> int:
        """Undo the attempt (run_dir, RunDoc, worktree): a launch that never ran spends nothing."""
        undone = _undo_start(root, name, run_dir, run_commit, clean_store)
        print(f"fallo tecnico: {message}")
        print(f"no se gasto el intento {identity['attempt']} de {task_id} {role}: reintentable{undone}")
        return code

    try:
        if not paseo_mode:
            sync = _scion(["scion", "templates", "sync", str(target.resolve()), "--project", cfg.project])
            if sync.returncode != 0:
                return technical_failure(
                    f"scion templates sync fallo ({sync.returncode}): {sync.stderr.strip()}", sync.returncode
                )

        shown = io.StringIO()
        with contextlib.redirect_stdout(shown):
            deskops_main(["show", "task", task_id, "--root", str(root)])
        prompt_path = (root / run_dir / "prompt.md").resolve()
        prompt_path.parent.mkdir(parents=True, exist_ok=True)
        preamble = ""
        if paseo_mode:
            preamble = _paseo_role_text(role, task_id, run_dir, root, _role_body(role_path)) + "\n"
        prompt_path.write_text(
            preamble
            + shown.getvalue().rstrip("\n")
            + "\n\n"
            + task_path.read_text(encoding="utf-8").rstrip("\n")
            + "\n\n"
            + _role_instructions(role, task_id, cfg.quick_gates, worktree, root, name, cfg.runtime),
            encoding="utf-8",
        )

        if worktree is not None:
            _ignore_worktrees(root)
            created = _git(root, "worktree", "add", "-q", "-b", _agent_branch(name), str(worktree), base)
            if created.returncode != 0:
                return technical_failure(f"worktree: git worktree add fallo: {_git_error(created)}", EXIT_WORKTREE)

        prompt = (
            f"Tu encargo esta en el archivo {prompt_path}. "
            "Lee el archivo completo antes de empezar y luego cumple el encargo que describe."
        )
        if paseo_mode:
            from deskops.runtime import paseo

            argv = paseo.run_argv(
                name,
                prompt,
                cwd=str(worktree or root),
                provider=str(role_cfg.provider),
                labels=dict(identity["labels"]),
                model=role_cfg.model,
                mode=role_cfg.mode,
            )
            started = _paseo(argv)
        else:
            argv = scion_start_argv(
                identity,
                prompt=prompt,
                project=cfg.project,
                workspace=cfg.workspace,
                template=role_name,
                harness_auth=role_cfg.harness_auth,
                config=str(target / "scion-env.yaml") if (target / "scion-env.yaml").is_file() else role_cfg.env_config,
            )
            started = _scion(argv)
    except BaseException:
        _undo_start(root, name, run_dir, run_commit, clean_store)
        raise
    if started.returncode != 0:
        _delete_failed_agent(cfg, name)
        detail = started.stderr.strip() or started.stdout.strip() or f"codigo {started.returncode}"
        return technical_failure(f"{cfg.runtime} start fallo ({started.returncode}): {detail}", started.returncode)
    agent = next((item for item in _list_agents(cfg) if str(item.get("name")) == name), None)
    if agent is not None and str(agent.get("phase", "")) in FAILED_PHASES:
        _delete_failed_agent(cfg, name)
        return technical_failure(
            f"el agente {name} quedo en fase {agent.get('phase')} tras {cfg.runtime} start", EXIT_SCION_ERROR
        )
    if agent is not None:
        from deskops.runtime.scion import confirm_scion_dispatch

        try:
            confirm_scion_dispatch(root, run_dir)
        except Exception as exc:  # noqa: BLE001 - confirmation is best effort
            print(f"aviso: no se pudo confirmar el despacho de {name}: {exc}")
    print(f"agente {name} run_dir {run_dir}")
    return 0


def _delete_failed_agent(cfg: DispatchConfig, name: str) -> None:
    """Best effort: drop an agent the runtime left behind (error phase), so the same name can start again."""
    for item in _list_agents(cfg):
        if str(item.get("name")) != name:
            continue
        if cfg.runtime == "paseo":
            from deskops.runtime import paseo

            _paseo(paseo.delete_argv(str(item.get("id") or name)))
        else:
            _scion(["scion", "delete", name, "--project", cfg.project, "--yes"])


def _undo_start(root: Path, name: str, run_dir: str, run_commit: str, clean_store: list[str] = ()) -> str:
    """Undo what ``start`` left for agent ``name``: worktree and branch, RunDoc, run_dir and its commit.

    The run_dir is what counts as an attempt, so removing it gives the attempt back. The RunDoc
    commit is dropped (soft reset) when it is still HEAD, and the store files in ``clean_store``
    (unchanged before the launch) go back to HEAD; otherwise the removal is committed with pathspec. Returns a
    note for the operator ("" when everything was undone silently).
    """
    from deskops import doc_access
    from deskops.runtime.scion import _slug

    paths = _run_store_paths(root, name)
    if _worktree_path(root, name).exists() or _branch_exists(root, _agent_branch(name)):
        _remove_worktree(root, name)
    with contextlib.suppress(Exception):
        doc_access.untrack_doc(root, f"run-{_slug(name)}")
    shutil.rmtree(root / run_dir, ignore_errors=True)
    if not run_commit:
        return ""
    if _git(root, "rev-parse", "HEAD").stdout.strip() == run_commit:
        reset = _git(root, "reset", "-q", "--soft", "HEAD^")
        if reset.returncode == 0:
            _git(root, "reset", "-q", "--", *paths)
            if clean_store:
                _git(root, "checkout", "-q", "HEAD", "--", *clean_store)
            return ""
    _git(root, "add", "-A", "--", *paths)
    done = _git(
        root, "commit", "-q", "-m", f"run: {name} deshecho (fallo tecnico de scion)", "-m", "[skip ci]", "--", *paths
    )
    if done.returncode != 0:
        return f" (aviso: no se pudo commitear el borrado del RunDoc: {_git_error(done)})"
    return f" (commit 'run: {name} deshecho')"


def _scion_pytest_tmp() -> str:
    return os.environ.get("DESKOPS_SCION_PYTEST_TMP") or SCION_PYTEST_TMP


def _clean_scion_pytest_tmp(cfg: DispatchConfig, reaped: set[str]) -> bool:
    """Remove scion's pytest temp dir when no agent of the project is left running."""
    if cfg.runtime != "scion":
        return False
    for agent in _list_agents(cfg):
        if agent.get("phase") == "running" and str(agent.get("name")) not in reaped:
            return False
    path = Path(_scion_pytest_tmp())
    if not path.is_dir():
        return False
    shutil.rmtree(path, ignore_errors=True)
    return True


def _kind_queued(root: Path, task_id: str, kind: str) -> bool:
    """True when a job of ``kind`` for the task is pending or running, whatever the attempt."""
    from deskops import queue

    base = queue.queue_dir(root)
    for state in ("pending", "running"):
        for path in queue._jobs(base, state):
            try:
                job = queue._read_job(path)
            except (OSError, ValueError):
                continue
            if job.get("kind") == kind and job.get("task_id") == task_id:
                return True
    return False


def _tester_queued(root: Path, task_id: str) -> bool:
    return _kind_queued(root, task_id, "dispatch-tester")


def _delivered(root: Path, task_id: str, role: str, name: str) -> int:
    """An attempt left result-summary.md: its delivery is done, so no further attempt is launched.

    Enqueues the reap (when the desk declares a dispatch-reap job and none is queued)
    and exits with EXIT_DELIVERED, which is in no job's retry_exit_codes: the queue
    must not retry the start that discovered the delivery.
    """
    print(f"entrega hecha: {name} ({role}) dejo result-summary.md; no se lanza otro intento de {task_id}")
    if "dispatch-reap" in DeskConfig.load(root / "desk").queue_jobs and not _kind_queued(
        root, task_id, "dispatch-reap"
    ):
        from deskops import queue

        queue.enqueue(root, "dispatch-reap", task_id, None)
        print("encolado: dispatch-reap")
    return EXIT_DELIVERED


def _limits_reason_from_log(text: str) -> str:
    """Cause named in the last ``[LIMITS_EXCEEDED]`` line of an agent log, or ""."""
    reason = ""
    for line in text.splitlines():
        if "[LIMITS_EXCEEDED]" not in line:
            continue
        for candidate in LIMITS_REASONS:
            if candidate in line:
                reason = candidate
    return reason


def _scion_limits_reason(cfg: DispatchConfig, name: str) -> str:
    """Why scion stopped ``name`` for a limit, read from its log before it is deleted."""
    if cfg.runtime != "scion":
        return ""
    result = _scion(["scion", "logs", name, "--project", cfg.project, "-n", "1000"])
    if result.returncode != 0:
        return ""
    return _limits_reason_from_log(result.stdout or "")


def _record_limits_reason(root: Path, name: str, role: str, reason: str) -> None:
    """Store ``reason`` in the RunDoc of ``name``; a missing or unreadable RunDoc is skipped."""
    if not reason:
        return
    from deskops import doc_access
    from deskops.models.run import RunDoc

    path = root / _run_dir_for(name, role) / "run.md"
    if not path.is_file():
        return
    try:
        payload = doc_access.read_doc(path, RunDoc)
        if payload.get("limits_exceeded_reason") == reason:
            return
        payload["limits_exceeded_reason"] = reason
        doc_access.write_doc(root, path, RunDoc, payload)
    except Exception as exc:  # noqa: BLE001 - recording the cause must not block the reap
        print(f"aviso: no se pudo guardar el motivo de limits_exceeded de {name}: {exc}")


def _record_requested_stop(root: Path, name: str, role: str, requested: bool) -> None:
    """Leave the RunDoc of ``name`` as aborted (stopped, not failed) after a requested stop.

    A missing or unreadable RunDoc is skipped, and a RunDoc that already has
    an outcome (e.g. success from a closeout) is never rewritten.
    """
    if not requested:
        return
    from deskops import doc_access
    from deskops.models.run import RunDoc

    path = root / _run_dir_for(name, role) / "run.md"
    if not path.is_file():
        return
    try:
        payload = doc_access.read_doc(path, RunDoc)
        if payload.get("outcome") not in ("", "in_progress"):
            return
        payload["outcome"] = "aborted"
        if not payload.get("ended_at"):
            payload["ended_at"] = datetime.now(UTC).replace(microsecond=0).isoformat()
        doc_access.write_doc(root, path, RunDoc, payload)
    except Exception as exc:  # noqa: BLE001 - recording the stopped run must not block the reap
        print(f"aviso: no se pudo guardar la parada pedida de {name}: {exc}")


def reap(root: Path, task_id: str) -> int:  # noqa: C901  funcion legada compleja
    from deskops.runtime.scion import _scion_task_label

    cfg = _dispatch_config(root)
    label = _scion_task_label(task_id)  # no TaskDoc read: the task may be closed already
    alive = 0
    reaped: set[str] = set()
    alive_names: set[str] = set()  # listados y no cosechados: nunca se integran como huérfanos
    failed = False
    conflict = False
    busy = False
    integrated = False
    tester_alive = False
    for agent in _list_agents(cfg):
        labels = agent.get("labels") or {}
        if labels.get("deskops.task_id") != label:
            continue
        name = str(agent.get("name"))
        role = str(labels.get("deskops.role", ""))
        phase = str(agent.get("phase", ""))
        activity = str(agent.get("activity", ""))
        reason = ""
        if phase != "running":
            reason = f"phase:{phase}"
        elif activity in DONE_ACTIVITIES:
            reason = f"activity:{activity}"
        elif (root / _run_dir_for(name, role) / "result-summary.md").exists():
            reason = "result-summary"
        if not reason:
            print(f"{name} {role} vivo")
            alive_names.add(name)
            alive += 1
            if role == "tester":
                tester_alive = True
            continue
        if role == "executor":
            if reason == "result-summary" and phase == "running" and activity not in ("completed", "stopped", "exited"):
                print(f"en espera: {name} sigue vivo")
                alive_names.add(name)
                busy = True
                continue
            waiting = _dirty_worktree_message(root, name)
            if waiting:
                print(waiting)
                alive_names.add(name)
                busy = True
                continue
        # Read the cause before deleting the agent: its log goes away with it.
        limits_reason = _scion_limits_reason(cfg, name) if reason == "activity:limits_exceeded" else ""
        step, code = _stop_and_delete(cfg, agent)
        if step:
            print(f"{name} {role} error:{code}")
            alive_names.add(name)
            failed = True
            continue
        _record_limits_reason(root, name, role, limits_reason)
        _record_requested_stop(root, name, role, _requested_stop(agent))
        if cfg.runtime == "paseo":
            shutil.rmtree(f"/tmp/pytest-{name}", ignore_errors=True)
        print(f"{name} {role} {reason}:{limits_reason}" if limits_reason else f"{name} {role} {reason}")
        reaped.add(name)
        if role == "executor":
            code, message = _integrate_branch(root, name, task_id)
            if message:
                print(f"{name} {message}")
            if code == EXIT_BUSY:
                busy = True
            elif code:
                conflict = True
            else:
                integrated = True
    # Huérfanas: un reap anterior pudo borrar al agente y fallar (p. ej. index.lock)
    # antes de integrar, dejando la rama deskops/<ejecutor> con commits fuera de la
    # base y ningún agente que scion liste. Sin TaskDoc legible no hay identidad que
    # derivar y la rama no se puede atribuir a esta tarea: se salta.
    orphan_names: list[str] = []
    try:
        from deskops.runtime.scion import scion_child_identity

        task_path = _task_path(root, task_id)
        orphan_names = [scion_child_identity(task_path, "executor", attempt)["name"] for attempt in (1, 2)]
    except Exception:  # noqa: BLE001 - derivar la identidad no debe bloquear el reap
        orphan_names = []
    for name in orphan_names:
        if name in reaped or name in alive_names:
            continue
        if not _branch_exists(root, _agent_branch(name)):
            continue
        code, message = _integrate_branch(root, name, task_id)
        if message:
            print(f"{name} {message}")
        if code == EXIT_BUSY:
            busy = True
        elif code:
            conflict = True
        elif "integrado" in message:
            integrated = True
    if (
        integrated
        and not tester_alive
        and "dispatch-tester" in DeskConfig.load(root / "desk").queue_jobs
        and not _tester_queued(root, task_id)
    ):
        from deskops import queue

        queue.enqueue(root, "dispatch-tester", task_id, "reap")
        print("encolado: dispatch-tester")
    if _clean_scion_pytest_tmp(cfg, reaped):
        print(f"limpieza: {_scion_pytest_tmp()}")
    if alive:
        return EXIT_ALIVE
    if conflict:
        return EXIT_WORKTREE
    if busy:
        return EXIT_BUSY
    return EXIT_SCION_ERROR if failed else 0


def _role_body(role_path: Path) -> str:
    """The prose body of a RoleDoc (what follows its front matter)."""
    text = role_path.read_text(encoding="utf-8")
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end >= 0:
            text = text[end + 4 :]
    return text.strip()


class DispatchCLI:
    """`deskops dispatch {start|reap}`; the subcommand is required."""

    def run(self, args: Any) -> int:
        root = Path(args.root).resolve()
        cmd = args.dispatch_command
        if cmd == "start":
            return start(root, args.agent_role, args.task)
        if cmd == "reap":
            return reap(root, args.task)
        raise UsageError(f"Unknown dispatch command: {cmd}")
