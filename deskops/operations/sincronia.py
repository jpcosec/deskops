"""``deskops sync``: what is not integrated, and which desks are behind, on every machine.

One row per project (its GitHub repo). A clone in some machine is a copy of that project's main
branch, not another project, and a worktree is temporary work hanging from a copy.

It only reports. Each machine runs ``deskops/sync_probe.py`` (this one directly, the others over
SSH) and GitHub answers for branches and pull requests, so no repo is fetched or written. A merged
pull request is matched by its head commit, because a squash leaves the branch looking pending.
What could not be read is ``no_revisado``, never ``al_dia``.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from collections import Counter
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .. import sync_probe
from ._comun import _config
from .interface import OperationError, _operation

LOCAL = "local"
PROBE_TIMEOUT = 180
GH_TIMEOUT = 60
WORKERS = 6
STATES = ("al_dia", "aplicable", "requiere_decision", "no_revisado")
CURRENT, APPLY, DECIDE, UNKNOWN = STATES

ACTIVE, FINISHED, BASE, GHOST, ABANDONED = "activo", "terminado", "base", "fantasma", "abandonado"
ACTIVE_DAYS = 7
MAIN_BRANCHES = ("dev", "main", "master")

Cause = tuple[str, str]

_GITHUB_REMOTE = re.compile(
    r"^(?:https://(?:[^/@]*@)?github\.com/|(?:ssh://)?git@github[^:/]*[:/])([^/]+/[^/]+?)(?:\.git)?/?$"
)


def _run(
    argv: list[str],
    *,
    stdin: str | None = None,
    env: dict[str, str] | None = None,
    cwd: str | None = None,
    timeout: int,
) -> str:
    """The stdout of ``argv``; raises ``OperationError`` with its last error line."""
    try:
        done = subprocess.run(
            argv, input=stdin, capture_output=True, text=True, timeout=timeout, env=env, cwd=cwd, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise OperationError(f"{argv[0]}: {type(exc).__name__}") from exc
    if done.returncode != 0:
        detail = (done.stderr.strip().splitlines() or ["sin detalle"])[-1]
        raise OperationError(f"{argv[0]}: {detail[:200]}")
    return done.stdout


def _probe_host(host: dict[str, Any], exclude: list[str]) -> dict[str, Any]:
    request = json.dumps({"roots": host["roots"], "exclude": exclude})
    source = Path(sync_probe.__file__).read_text(encoding="utf-8")
    argv = [sys.executable, "-I", "-", request]
    if host.get("ssh"):
        argv = [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=10",
            host["ssh"],
            f"python3 -I - {shlex.quote(request)}",
        ]
    try:
        return json.loads(_run(argv, stdin=source, timeout=PROBE_TIMEOUT).strip().splitlines()[-1])
    except (OperationError, ValueError, IndexError) as exc:
        return {"error": str(exc) or "respuesta vacía", "repos": [], "missing_roots": []}


def _slug(remote: str) -> str:
    """``owner/name`` of a GitHub remote, through ``github.com`` or an SSH alias of it."""
    match = _GITHUB_REMOTE.search(remote)
    return match.group(1) if match else ""


def gh_env(account: dict[str, Any]) -> dict[str, str]:
    """The environment that makes ``gh`` act as ``account``; its active account when it names none."""
    env = dict(os.environ)
    if account.get("gh_user"):
        env["GH_TOKEN"] = _run(["gh", "auth", "token", "--user", account["gh_user"]], timeout=GH_TIMEOUT).strip()
    return env


def _github(slug: str, account: dict[str, Any], cwd: str | None = None) -> dict[str, Any]:
    """Branch tips and pull requests of ``slug``, read with the account of its organization.

    ``cwd`` is a checkout of it, for a machine whose ``gh`` picks the account by folder."""
    try:
        env = gh_env(account)
        tips = _run(
            [
                "gh",
                "api",
                "--paginate",
                f"repos/{slug}/branches?per_page=100",
                "-q",
                '.[] | "\\(.name) \\(.commit.sha)"',
            ],
            env=env,
            cwd=cwd,
            timeout=GH_TIMEOUT,
        )
        pulls = _run(
            ["gh", "pr", "list", "-R", slug, "--state", "all", "--limit", "1000", "--json", "number,state,headRefOid"],
            env=env,
            cwd=cwd,
            timeout=GH_TIMEOUT,
        )
        return {"tips": dict(line.rsplit(" ", 1) for line in tips.splitlines()), "pulls": json.loads(pulls)}
    except (OperationError, ValueError) as exc:
        return {"error": str(exc)}


def _pulls_at(github: dict[str, Any], head: str) -> dict[str, str]:
    """State -> ``#n`` of the pull requests whose head is exactly ``head``."""
    return {pull["state"]: f"#{pull['number']}" for pull in github["pulls"] if pull["headRefOid"] == head}


def _published(github: dict[str, Any], head: str) -> bool:
    return head in github["tips"].values() or bool(_pulls_at(github, head))


def _dirty(row: dict[str, Any], label: str) -> list[Cause]:
    if not row["head"]:
        return [(DECIDE, f"{label}: repo sin ningún commit, {row['dirty']} archivos sin commitear")]
    if row["dirty"] is None or row["only_here"] is None:
        return [(UNKNOWN, f"{label}: git no respondió")]
    if not row["dirty"]:
        return []
    return [(DECIDE, f"{label}: {row['dirty']} sin commitear ({row['dirty_desk']} en desk/)")]


def _main_checkout(row: dict[str, Any], base: str, github: dict[str, Any]) -> list[Cause]:
    causes = _dirty(row, "copia")
    if row["branch"] != base:
        causes.append((DECIDE, f"copia en {row['branch'] or 'HEAD suelto'}, no en {base}"))
    if row["only_here"] and not _published(github, row["head"]):
        causes.append((DECIDE, f"{row['branch'] or 'HEAD suelto'}: {row['only_here']} commits solo aquí"))
    elif row["branch"] == base and github["tips"].get(base) not in (None, row["head"]):
        causes.append((DECIDE if causes else APPLY, f"{base} distinto a GitHub: avanzar"))
    return causes


def worktree_state(row: dict[str, Any], github: dict[str, Any]) -> tuple[str, str]:
    """(state, why) of a worktree that is not the clone itself. The first rule that fits wins.

    A worktree without commits of its own and less than a day old is work about to start."""
    if row.get("missing"):
        return GHOST, "la carpeta ya no existe"
    if github.get("error"):
        return UNKNOWN, "GitHub no respondió"
    if not row["head"] or None in (row["dirty"], row["only_here"], row["age_days"]):
        return UNKNOWN, "git no respondió"
    pulls = _pulls_at(github, row["head"])
    if "OPEN" in pulls:
        return ACTIVE, f"PR {pulls['OPEN']} abierto"
    if "MERGED" in pulls:
        return FINISHED, f"PR {pulls['MERGED']} integrado"
    if row["outside_base"] == 0 and row["age_days"] >= 1:
        return BASE, "sin commits propios"
    if row["age_days"] <= ACTIVE_DAYS:
        return ACTIVE, f"último movimiento hace {row['age_days']} días"
    return ABANDONED, f"{row['age_days']} días quieto y sin PR abierto"


def _worktree_row(row: dict[str, Any], github: dict[str, Any], host: str) -> tuple[str, dict[str, Any]]:
    """(level, output row) of one worktree. Active work is not a pending: only the rest counts."""
    state, why = worktree_state(row, github)
    causes = [why]
    dirty = row.get("dirty")
    if dirty:
        causes.append(f"{dirty} sin commitear")
    if row["locked"]:
        causes.append("bloqueado en git")
    if state == ABANDONED and row["only_here"] and not _published(github, row["head"]):
        causes.append(f"{row['only_here']} commits solo aquí")
    level = {ACTIVE: CURRENT, ABANDONED: DECIDE, UNKNOWN: UNKNOWN}.get(state, APPLY)
    if level == APPLY and (dirty or row["locked"]):
        level = DECIDE
    return level, {"host": host, "path": row["path"], "estado": state, "causas": causes}


def _branch_causes(repo: dict[str, Any], github: dict[str, Any]) -> list[Cause]:
    """The local branches no worktree has checked out."""
    in_worktree = {row.get("branch") for row in repo["worktrees"]}
    causes: list[Cause] = []
    pushed = []
    for row in repo["branches"]:
        if row["name"] in in_worktree or row["name"] in MAIN_BRANCHES:
            continue
        pulls = _pulls_at(github, row["head"])
        if "MERGED" in pulls:
            causes.append((APPLY, f"rama {row['name']}: PR {pulls['MERGED']} integrado, borrar"))
        elif row["only_here"] is None:
            causes.append((UNKNOWN, f"rama {row['name']}: git no respondió"))
        elif row["only_here"] and not _published(github, row["head"]):
            causes.append((DECIDE, f"rama {row['name']} ({row['date']}): {row['only_here']} commits solo aquí"))
        elif "OPEN" not in pulls:
            pushed.append(row["name"])
    if pushed:
        causes.append((DECIDE, f"ramas subidas sin PR abierto: {', '.join(pushed)}"))
    return causes


def _desk_causes(desk: dict[str, Any] | None) -> list[Cause]:
    causes: list[Cause] = []
    if desk and desk["integrated"]:
        causes.append((DECIDE, f"desk: tareas integradas sin cerrar: {', '.join(desk['integrated'])}"))
    if desk and desk["inbox"]:
        causes.append((DECIDE, f"desk: {desk['inbox']} notas en el inbox"))
    return causes


def _account_causes(repo: dict[str, Any], account: dict[str, Any]) -> list[Cause]:
    """The identity and SSH alias this machine must use with the organization."""
    causes: list[Cause] = []
    if account.get("email") and repo["email"] != account["email"]:
        causes.append((DECIDE, f"commitea como {repo['email'] or 'nadie'}, no como {account['email']}"))
    if account.get("ssh_alias") and f"@{account['ssh_alias']}:" not in repo["remote"]:
        causes.append((APPLY, f"el remoto no usa el alias {account['ssh_alias']}"))
    return causes


def _worst(levels: Iterable[str]) -> str:
    return max(levels, key=STATES.index, default=CURRENT)


def _project(org: str, repo: str, causes: list[Cause], **parts: Any) -> dict[str, Any]:
    """One output row; ``levels`` are the ones its copies and worktrees already add."""
    return {
        "estado": _worst([*parts.get("levels", []), *(level for level, _ in causes)]),
        "org": org,
        "repo": repo,
        "tareas": parts.get("tasks"),
        "causas": [text for _, text in causes],
        "copias": parts.get("copies", []),
        "worktrees": parts.get("worktrees", []),
    }


def _settings(root: str) -> dict[str, Any]:
    settings = _config(Path(root).resolve()).get("sync")
    if not isinstance(settings, dict) or not settings.get("roots"):
        raise OperationError(
            "falta sync.roots en la configuración del desk", fix="config set sync.roots '[\"~/repos\"]' --local"
        )
    return settings


def _probe_all(settings: dict[str, Any], only: str) -> dict[str, dict[str, Any]]:
    hosts = [{"name": LOCAL, "roots": settings["roots"]}, *(settings.get("hosts") or [])]
    chosen = [host for host in hosts if only in ("", host["name"])]
    if not chosen:
        raise OperationError(f"máquina '{only}' no está en sync.hosts ({', '.join(host['name'] for host in hosts)})")
    with ThreadPoolExecutor(WORKERS) as pool:
        answers = pool.map(lambda host: _probe_host(host, settings.get("exclude") or []), chosen)
        return dict(zip((host["name"] for host in chosen), answers, strict=True))


def _host_rows(host: str, answer: dict[str, Any]) -> list[dict[str, Any]]:
    """One ``no_revisado`` row for a machine that did not answer, and one per missing folder."""
    problems = [answer["error"]] if answer.get("error") else []
    problems += [f"no existe la carpeta {root}" for root in answer["missing_roots"]]
    return [_project("", "", [(UNKNOWN, f"{host}: {text}")]) for text in problems]


def _main_row(repo: dict[str, Any]) -> dict[str, Any] | None:
    return next((row for row in repo["worktrees"] if row["main"] and not row.get("missing")), None)


def _current(repo: dict[str, Any], github: dict[str, Any]) -> bool:
    """Whether this copy is at GitHub's tip: an older desk lists tasks and notes already closed
    there, so it is only judged once it catches up."""
    main = _main_row(repo)
    return github.get("tips", {}).get(repo["base"]) in (None, main["head"] if main else "")


def _copy_causes(repo: dict[str, Any], github: dict[str, Any], account: dict[str, Any], host: str) -> list[Cause]:
    main = _main_row(repo)
    causes: list[Cause] = [(DECIDE, f"{repo['stashes']} stashes")] if repo["stashes"] else []
    if github.get("error"):
        return [*(_dirty(main, "copia") if main else []), *causes]
    if main:
        causes = [*_main_checkout(main, repo["base"], github), *causes]
    causes += _branch_causes(repo, github)
    return causes + (_account_causes(repo, account) if host == LOCAL else [])


def _github_causes(github: dict[str, Any]) -> list[Cause]:
    if github.get("error"):
        return [(UNKNOWN, f"GitHub no respondió: {github['error']}")]
    numbers = [f"#{pull['number']}" for pull in github["pulls"] if pull["state"] == "OPEN"]
    return [(DECIDE, f"{len(numbers)} PRs abiertos: {', '.join(numbers)}")] if numbers else []


def _project_row(
    slug: str, copies: list[tuple[str, dict[str, Any]]], github: dict[str, Any], account: dict[str, Any]
) -> dict[str, Any]:
    """The row of one GitHub repo: its copies per machine, their worktrees and its pull requests."""
    causes = _github_causes(github)
    desk = next((repo["desk"] for _, repo in copies if repo["desk"] and _current(repo, github)), None)
    causes += _desk_causes(desk)
    levels, rows, worktrees = [], [], []
    per_host = Counter(host for host, _ in copies)
    for host, repo in copies:
        own = _copy_causes(repo, github, account, host)
        if per_host[host] > 1:
            own.append((DECIDE, f"{per_host[host]} copias en la misma máquina"))
        state = _worst(level for level, _ in own)
        levels.append(state)
        rows.append({"host": host, "path": repo["path"], "estado": state, "causas": [text for _, text in own]})
        for row in repo["worktrees"]:
            if not row["main"]:
                level, shown = _worktree_row(row, github, host)
                levels.append(level)
                worktrees.append(shown)
    tasks = desk["tasks"] if desk else None
    return _project(slug.split("/")[0], slug, causes, levels=levels, tasks=tasks, copies=rows, worktrees=worktrees)


def _no_remote_row(host: str, repo: dict[str, Any]) -> dict[str, Any]:
    causes: list[Cause] = [(DECIDE, "sin remoto en GitHub: su historia existe solo aquí")]
    for row in repo["worktrees"]:
        if not row.get("missing"):
            causes += _dirty(row, "copia" if row["main"] else f"worktree {Path(row['path']).name}")
    if repo["stashes"]:
        causes.append((DECIDE, f"{repo['stashes']} stashes"))
    copy = {"host": host, "path": repo["path"], "estado": DECIDE, "causas": [text for _, text in causes]}
    return _project(
        "",
        Path(repo["path"]).name,
        _desk_causes(repo["desk"]),
        levels=[_worst(level for level, _ in causes)],
        tasks=repo["desk"]["tasks"],
        copies=[copy],
    )


@_operation(cli=("sync",), surfaces=("cli",))
def sync(*, root: str = ".", org: str = "", host: str = "") -> list[dict[str, Any]]:
    """Report, without changing anything, the work not integrated and the desks behind on every
    machine of ``sync.hosts``: one row per project (``al_dia``, ``aplicable``,
    ``requiere_decision`` or ``no_revisado``) with its causes and open pull requests, its
    ``copias`` (the clones, one per machine) and its ``worktrees`` (``activo``, ``terminado``,
    ``base``, ``fantasma``, ``abandonado`` or ``no_revisado``).

    Reads ``sync`` from the desk config: ``roots``, ``exclude``, ``accounts.<org>`` (``gh_user``,
    ``email``, ``ssh_alias``) and ``hosts`` (``name``, ``ssh``, ``roots``). Repos of organizations
    without an account there are someone else's and are left out. ``org`` and ``host`` narrow it."""
    settings = _settings(root)
    accounts = settings.get("accounts") or {}
    answers = _probe_all(settings, host)
    rows = [row for name, answer in answers.items() for row in _host_rows(name, answer)]
    projects: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    for name, answer in answers.items():
        for repo in answer["repos"]:
            slug = _slug(repo["remote"])
            owner = slug.split("/")[0]
            if owner in accounts and org in ("", owner):
                projects.setdefault(slug, []).append((name, repo))
            elif not slug and repo["desk"] and not org:
                rows.append(_no_remote_row(name, repo))
    with ThreadPoolExecutor(WORKERS) as pool:
        githubs = list(pool.map(lambda slug: _github(slug, accounts[slug.split("/")[0]]), projects))
    for (slug, copies), github in zip(projects.items(), githubs, strict=True):
        rows.append(_project_row(slug, copies, github, accounts[slug.split("/")[0]]))
    return sorted(rows, key=lambda row: (row["org"], row["repo"], str(row["copias"])))
