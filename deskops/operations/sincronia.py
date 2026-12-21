"""``deskops sync``: what is not integrated, and which desks are behind, on every machine.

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
APPLY, DECIDE, UNKNOWN = STATES[1:]

Cause = tuple[str, str]

_GITHUB_REMOTE = re.compile(
    r"^(?:https://(?:[^/@]*@)?github\.com/|(?:ssh://)?git@github[^:/]*[:/])([^/]+/[^/]+?)(?:\.git)?/?$"
)


def _run(argv: list[str], *, stdin: str | None = None, env: dict[str, str] | None = None, timeout: int) -> str:
    """The stdout of ``argv``; raises ``OperationError`` with its last error line."""
    try:
        done = subprocess.run(argv, input=stdin, capture_output=True, text=True, timeout=timeout, env=env, check=False)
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


def _github(slug: str, account: dict[str, Any]) -> dict[str, Any]:
    """Branch tips and pull requests of ``slug``, read with the account of its organization."""
    env = dict(os.environ)
    try:
        if account.get("gh_user"):
            token = _run(["gh", "auth", "token", "--user", account["gh_user"]], timeout=GH_TIMEOUT)
            env["GH_TOKEN"] = token.strip()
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
            timeout=GH_TIMEOUT,
        )
        pulls = _run(
            ["gh", "pr", "list", "-R", slug, "--state", "all", "--limit", "1000", "--json", "number,state,headRefOid"],
            env=env,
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
    causes = _dirty(row, "checkout principal")
    if row["branch"] != base:
        causes.append((DECIDE, f"checkout principal en {row['branch'] or 'HEAD suelto'}, no en {base}"))
    if row["only_here"] and not _published(github, row["head"]):
        causes.append((DECIDE, f"{row['branch'] or 'HEAD suelto'}: {row['only_here']} commits solo aquí"))
    elif row["branch"] == base and github["tips"].get(base) not in (None, row["head"]):
        causes.append((DECIDE if causes else APPLY, f"{base} distinto a GitHub: avanzar"))
    return causes


def _extra_worktree(row: dict[str, Any], github: dict[str, Any]) -> list[Cause]:
    name = f"worktree {Path(row['path']).name}"
    causes = _dirty(row, name)
    pulls = _pulls_at(github, row["head"])
    if "OPEN" in pulls:
        return [*causes, (DECIDE, f"{name}: PR {pulls['OPEN']} abierto")]
    if "MERGED" in pulls or row["outside_base"] == 0:
        why = f"PR {pulls['MERGED']} integrado" if "MERGED" in pulls else "ya está en la base"
        return [*causes, (DECIDE if causes else APPLY, f"{name}: {why}, cerrar")]
    if row["only_here"] and not _published(github, row["head"]):
        return [*causes, (DECIDE, f"{name}: {row['only_here']} commits solo aquí")]
    return [*causes, (DECIDE, f"{name}: sin integrar y sin PR abierto")]


def _worktree_causes(repo: dict[str, Any], github: dict[str, Any]) -> list[Cause]:
    causes: list[Cause] = []
    for index, row in enumerate(repo["worktrees"]):
        if row.get("missing"):
            causes.append((APPLY, f"worktree {Path(row['path']).name}: ya no existe en disco, git worktree prune"))
        elif index == 0:
            causes += _main_checkout(row, repo["base"], github)
        else:
            causes += _extra_worktree(row, github)
    return causes


def _branch_causes(repo: dict[str, Any], github: dict[str, Any]) -> list[Cause]:
    """The local branches no worktree has checked out."""
    in_worktree = {row.get("branch") for row in repo["worktrees"]}
    causes: list[Cause] = []
    pushed = []
    for row in repo["branches"]:
        if row["name"] in in_worktree or row["name"] in ("dev", "main", "master"):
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


def _desk_causes(repo: dict[str, Any]) -> list[Cause]:
    desk = repo["desk"] or {}
    causes: list[Cause] = []
    if desk.get("integrated"):
        causes.append((DECIDE, f"desk: tareas integradas sin cerrar: {', '.join(desk['integrated'])}"))
    if desk.get("inbox"):
        causes.append((DECIDE, f"desk: {desk['inbox']} notas en el inbox"))
    if repo["stashes"]:
        causes.append((DECIDE, f"{repo['stashes']} stashes"))
    return causes


def _account_causes(repo: dict[str, Any], account: dict[str, Any]) -> list[Cause]:
    """The identity and SSH alias this machine must use with the organization."""
    causes: list[Cause] = []
    if account.get("email") and repo["email"] != account["email"]:
        causes.append((DECIDE, f"commitea como {repo['email'] or 'nadie'}, no como {account['email']}"))
    if account.get("ssh_alias") and f"@{account['ssh_alias']}:" not in repo["remote"]:
        causes.append((APPLY, f"el remoto no usa el alias {account['ssh_alias']}"))
    return causes


def _no_remote_causes(repo: dict[str, Any]) -> list[Cause]:
    causes: list[Cause] = [(DECIDE, "sin remoto en GitHub: su historia existe solo aquí")]
    for row in repo["worktrees"]:
        if not row.get("missing"):
            causes += _dirty(row, f"worktree {Path(row['path']).name}")
    return causes + _desk_causes(repo)


def _row(repo: dict[str, Any], host: str, slug: str, causes: list[Cause]) -> dict[str, Any]:
    state = max((level for level, _ in causes), key=STATES.index, default=STATES[0])
    return {
        "estado": state,
        "org": slug.split("/")[0],
        "repo": slug or Path(repo["path"]).name,
        "host": host,
        "path": repo["path"],
        "tareas": repo["desk"]["tasks"] if repo["desk"] else None,
        "causas": [text for _, text in causes],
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
    return [
        {"estado": UNKNOWN, "org": "", "repo": "", "host": host, "path": "", "tareas": None, "causas": [text]}
        for text in problems
    ]


def _current(repo: dict[str, Any], github: dict[str, Any]) -> bool:
    """Whether the main checkout is at GitHub's tip: an older desk lists tasks and notes already
    closed there, so it is only judged once it catches up."""
    head = next((row["head"] for row in repo["worktrees"] if not row.get("missing")), "")
    return github["tips"].get(repo["base"]) in (None, head)


def _repo_causes(repo: dict[str, Any], github: dict[str, Any], account: dict[str, Any], host: str) -> list[Cause]:
    if github.get("error"):
        return [(UNKNOWN, f"GitHub no respondió: {github['error']}"), *_desk_causes(repo)]
    causes = [*_worktree_causes(repo, github), *_branch_causes(repo, github)]
    causes += _desk_causes(repo if _current(repo, github) else {**repo, "desk": None})
    return causes + (_account_causes(repo, account) if host == LOCAL else [])


def _pull_rows(githubs: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for slug, github in githubs.items():
        numbers = [f"#{pull['number']}" for pull in github.get("pulls", []) if pull["state"] == "OPEN"]
        if numbers:
            rows.append(
                {
                    "estado": DECIDE,
                    "org": slug.split("/")[0],
                    "repo": slug,
                    "host": "github",
                    "path": "",
                    "tareas": None,
                    "causas": [f"{len(numbers)} PRs abiertos: {', '.join(numbers)}"],
                }
            )
    return rows


@_operation(cli=("sync",), surfaces=("cli",))
def sync(*, root: str = ".", org: str = "", host: str = "") -> list[dict[str, Any]]:
    """Report, without changing anything, the work not integrated and the desks behind on every
    machine of ``sync.hosts``: one row per repo and machine (``al_dia``, ``aplicable``,
    ``requiere_decision`` or ``no_revisado``) with its causes, plus the open pull requests.

    Reads ``sync`` from the desk config: ``roots``, ``exclude``, ``accounts.<org>`` (``gh_user``,
    ``email``, ``ssh_alias``) and ``hosts`` (``name``, ``ssh``, ``roots``). Repos of organizations
    without an account there are someone else's and are left out. ``org`` and ``host`` narrow it."""
    settings = _settings(root)
    accounts = settings.get("accounts") or {}
    answers = _probe_all(settings, host)
    rows = [row for name, answer in answers.items() for row in _host_rows(name, answer)]
    seen = [(name, repo, _slug(repo["remote"])) for name, answer in answers.items() for repo in answer["repos"]]
    owners = {slug: slug.split("/")[0] for _, _, slug in seen}
    slugs = sorted(slug for slug, owner in owners.items() if owner in accounts and org in ("", owner))
    with ThreadPoolExecutor(WORKERS) as pool:
        read = pool.map(lambda slug: _github(slug, accounts[owners[slug]]), slugs)
        githubs = dict(zip(slugs, read, strict=True))
    for name, repo, slug in seen:
        if slug in githubs:
            causes = _repo_causes(repo, githubs[slug], accounts[owners[slug]], name)
            rows.append(_row(repo, name, slug, causes))
        elif not slug and repo["desk"] and not org:
            rows.append(_row(repo, name, "", _no_remote_causes(repo)))
    rows += _pull_rows(githubs)
    return sorted(rows, key=lambda row: (row["org"], row["repo"], row["host"], row["path"]))
