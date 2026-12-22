"""``deskops worktrees finish``: integrate and remove the worktrees of one repo that are done.

Without ``apply`` it only says what it would do. A worktree is removed when nothing in it can be
lost: its commits are in GitHub, it has no uncommitted or ignored files worth keeping and no process
uses it. Whatever does not pass stays, with the reason.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from .. import sync_probe
from . import sincronia
from ._comun import _config
from .interface import OperationError, _operation
from .sincronia import ACTIVE, BASE, FINISHED, GHOST, MAIN_BRANCHES

GIT_TIMEOUT = 120
MERGE_READS = 5
MERGE_WAIT = 3.0
IN_PROGRESS = ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG")
# Ignored files that a tool rebuilds by itself; any other ignored file keeps the worktree.
CACHES = {
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".venv",
    "node_modules",
    ".coverage",
    ".sldb_cache",
    ".deskops.log",
}
GREEN = {"SUCCESS", "NEUTRAL", "SKIPPED"}


def _git(root: str, *args: str) -> str:
    return sincronia._run(["git", "-C", root, *args], timeout=GIT_TIMEOUT)


def _is_cache(path: str) -> bool:
    parts = path.strip('"').rstrip("/").split("/")
    return bool(CACHES & set(parts)) or parts[-1].endswith((".pyc", ".egg-info")) or path.startswith(".sldb/core")


def _submodules(path: str) -> list[str]:
    script = 'echo "$toplevel/$sm_path"'
    return _git(path, "submodule", "foreach", "--quiet", "--recursive", script).splitlines()


def _files_kept(path: str) -> list[str]:
    """Uncommitted changes and ignored files that removing the checkout ``path`` would lose."""
    lines = _git(path, "status", "--porcelain", "--ignored").splitlines()
    ignored = [line[3:] for line in lines if line.startswith("!! ") and not _is_cache(line[3:])]
    dirty = sum(not line.startswith("!! ") for line in lines)
    reasons = [f"{dirty} archivos sin commitear"] if dirty else []
    if ignored:
        reasons.append(f"archivos ignorados por git: {', '.join(ignored[:3])}{' …' if len(ignored) > 3 else ''}")
    return reasons


def _submodule_kept(path: str) -> list[str]:
    """What only the submodule at ``path`` has: git deletes its repo together with the worktree."""
    name = f"submódulo {Path(path).name}"
    reasons = [f"{name}: {reason}" for reason in _files_kept(path)]
    if _git(path, "rev-list", "--max-count=1", "HEAD", "--branches", "--not", "--remotes").strip():
        reasons.append(f"{name}: commits sin subir")
    if _git(path, "stash", "list").strip():
        reasons.append(f"{name}: stashes")
    return reasons


def _users(path: str) -> list[str]:
    """The processes working inside ``path`` or started with a file of it."""
    if not os.path.isdir("/proc/self"):
        return ["no se pudo revisar si algún proceso lo usa"]
    inside = path.rstrip("/") + "/"
    found = []
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            cwd = os.readlink(f"/proc/{pid}/cwd")
            argv = Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
        except OSError:
            continue  # it ended, or it belongs to another user
        if any((item + "/").startswith(inside) for item in (cwd, *argv)):
            found.append(f"en uso por el proceso {pid} ({Path(argv[0]).name})")
    return found


def _obstacles(row: dict[str, Any]) -> list[str]:
    """Every reason not to remove the worktree of ``row``; empty when nothing would be lost."""
    path = row["path"]
    reasons = ["bloqueado en git"] if row["locked"] else []
    gitdir = Path(_git(path, "rev-parse", "--absolute-git-dir").strip())
    reasons += [f"operación de git a medias ({name})" for name in IN_PROGRESS if (gitdir / name).exists()]
    reasons += _files_kept(path)
    for submodule in _submodules(path):
        reasons += _submodule_kept(submodule)
    return reasons + _users(os.path.realpath(path))


def _ghost_metadata(common: str, path: str) -> Path | None:
    for entry in Path(common, "worktrees").glob("*/gitdir"):
        if entry.read_text(encoding="utf-8").strip() == f"{path}/.git":
            return entry.parent
    return None


def _ghost_obstacles(row: dict[str, Any], common: str) -> list[str]:
    """Why the record of a worktree whose folder is gone must stay: it still holds something."""
    if row["locked"]:
        return ["bloqueado en git"]
    metadata = _ghost_metadata(common, row["path"])
    if metadata is None:
        return ["no se encontró su registro"]
    if (metadata / "modules").exists():
        return ["su registro guarda submódulos"]
    try:
        sincronia._run(
            ["git", f"--git-dir={metadata}", "diff-index", "--cached", "--quiet", "HEAD"], timeout=GIT_TIMEOUT
        )
    except OperationError:
        return ["su registro guarda cambios en el índice"]
    return []


def _merge_obstacles(pull: dict[str, Any], head: str, base: str) -> list[str]:
    """Why the pull request is not ready. ``CLEAN`` alone also covers a repo without any check."""
    reasons = ["es borrador"] if pull["isDraft"] else []
    if pull["headRefOid"] != head:
        reasons.append("su cabeza en GitHub ya no es este commit")
    if pull["baseRefName"] != base:
        reasons.append(f"apunta a {pull['baseRefName']}, no a {base}")
    if pull["mergeStateStatus"] != "CLEAN":
        reasons.append(f"GitHub lo da por {pull['mergeStateStatus']}")
    checks = [check.get("conclusion") or check.get("state") or "" for check in pull["statusCheckRollup"]]
    if "SUCCESS" not in checks:
        reasons.append("ningún check en verde")
    elif set(checks) - GREEN:
        reasons.append("checks sin pasar")
    return reasons


def _remove(root: str, row: dict[str, Any]) -> None:
    """Remove the worktree and its local branch. git refuses any worktree with submodules unless
    forced, and those were checked in ``_obstacles``."""
    force = ["--force"] if _submodules(row["path"]) else []
    _git(root, "worktree", "remove", *force, row["path"])
    branch = row["branch"]
    if branch and branch not in MAIN_BRANCHES:
        if _git(root, "rev-parse", f"refs/heads/{branch}").strip() == row["head"]:
            _git(root, "branch", "-D", branch)


def _forget(root: str, row: dict[str, Any]) -> str:
    """Drop the record of a worktree whose folder is gone, keeping its commits in a branch."""
    done = "registro limpiado"
    if not row["branch"] and not _git(root, "for-each-ref", "--contains", row["head"], "--count=1").strip():
        rescue = f"rescate/{Path(row['path']).name}-{row['head'][:9]}"
        _git(root, "branch", rescue, row["head"])
        done += f"; sus commits quedan en {rescue}"
    _git(root, "worktree", "remove", "--force", row["path"])
    return done


class _Finish:
    """One run over a repo: the project it belongs to and whether it may change anything."""

    def __init__(self, repo: dict[str, Any], slug: str, account: dict[str, Any], apply: bool) -> None:
        self.repo, self.slug, self.apply = repo, slug, apply
        self.env = sincronia.gh_env(account)
        self.github = sincronia._github(slug, account, repo["path"])
        if self.github.get("error"):
            raise OperationError(f"GitHub no respondió: {self.github['error']}")

    def _gh(self, *args: str) -> str:
        argv = ["gh", "pr", *args, "-R", self.slug]
        return sincronia._run(argv, env=self.env, cwd=self.repo["path"], timeout=sincronia.GH_TIMEOUT)

    def _pull(self, number: str) -> dict[str, Any]:
        fields = "state,isDraft,baseRefName,headRefOid,mergeStateStatus,statusCheckRollup"
        return json.loads(self._gh("view", number, "--json", fields))

    def _settled_pull(self, number: str) -> dict[str, Any]:
        """The pull request once GitHub computed whether it merges (it answers UNKNOWN meanwhile)."""
        for _ in range(MERGE_READS - 1):
            pull = self._pull(number)
            if pull["mergeStateStatus"] != "UNKNOWN":
                return pull
            time.sleep(MERGE_WAIT)
        return self._pull(number)

    def _merge(self, number: str, head: str) -> None:
        self._gh("merge", number, "--squash", "--match-head-commit", head)
        if self._pull(number)["state"] != "MERGED":
            raise OperationError(f"GitHub aún no integra el PR #{number}: el worktree se queda")

    def _ghost(self, row: dict[str, Any]) -> tuple[str, list[str]]:
        reasons = _ghost_obstacles(row, self.repo["common"])
        if reasons:
            return "dejar", reasons
        return (_forget(self.repo["path"], row) if self.apply else "limpiar registro"), []

    def _existing(self, row: dict[str, Any], state: str) -> tuple[str, list[str]]:
        opened = sincronia._pulls_at(self.github, row["head"]).get("OPEN", "").lstrip("#")
        if state not in (FINISHED, BASE) and not (state == ACTIVE and opened):
            return "dejar", []
        reasons = _obstacles(row)
        if opened:
            reasons += _merge_obstacles(self._settled_pull(opened), row["head"], self.repo["base"])
        if reasons:
            return "dejar", reasons
        if not self.apply:
            return ("mergear y borrar" if opened else "borrar"), []
        if opened:
            self._merge(opened, row["head"])
        _remove(self.repo["path"], row)
        return ("mergeado y borrado" if opened else "borrado"), []

    def row(self, row: dict[str, Any]) -> dict[str, Any]:
        """What was done, or would be, with one worktree; a failure stops only that one."""
        state, why = sincronia.worktree_state(row, self.github)
        try:
            action, reasons = self._ghost(row) if state == GHOST else self._existing(row, state)
        except (OperationError, ValueError) as exc:
            action, reasons = "falló", [str(exc)]
        return {"worktree": row["path"], "estado": state, "accion": action, "causas": [why, *reasons]}


def _account(root: Path, owner: str) -> dict[str, Any]:
    """The configured account of ``owner``; else its own login in ``gh``; else the active one."""
    configured = ((_config(root).get("sync") or {}).get("accounts") or {}).get(owner)
    if configured:
        return configured
    try:
        sincronia._run(["gh", "auth", "token", "--user", owner], timeout=sincronia.GH_TIMEOUT)
    except OperationError:
        return {}
    return {"gh_user": owner}


@_operation(writes=True, cli=("worktrees", "finish"), surfaces=("cli",))
def worktrees_finish(*, root: str = ".", apply: bool = False, only: str = "") -> list[dict[str, Any]]:
    """Merge and remove the worktrees of this repo that are done; without ``--apply`` only say
    which ones and why the others stay.

    With ``--apply``, one at a time: squash-merges the open pull request that is not a draft, whose
    head is the worktree's commit and that GitHub gives as ready with its checks green, then removes
    the worktree and its local branch. It also removes the ones already merged or without commits of
    their own, and the records whose folder is gone. ``--only`` takes the folder name of one."""
    checkout = str(Path(root).resolve())
    common = sync_probe.git(checkout, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not common:
        raise OperationError(f"{checkout} no es un repo de git")
    repo = sync_probe.probe((common, checkout))
    slug = sincronia._slug(repo["remote"])
    if not slug or not repo["base"]:
        raise OperationError("el repo no tiene un remoto de GitHub con dev, main o master")
    rows = [row for row in repo["worktrees"] if not row["main"] and only in ("", Path(row["path"]).name)]
    if only and not rows:
        raise OperationError(f"no hay un worktree '{only}' en {repo['path']}")
    run = _Finish(repo, slug, _account(Path(repo["path"]), slug.split("/")[0]), apply)
    return [run.row(row) for row in rows]
