"""Read-only probe of the git repos and desks under some folders of one machine.

Standard library and git only, and nothing from deskops: ``deskops sync`` sends this file over
``ssh <host> python3 -`` so a machine with an old or broken deskops still answers. It prints one
JSON list and never fetches, writes or takes git's optional locks.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Any

GIT_TIMEOUT = 25
MAX_DEPTH = 5
WORKERS = 6
SUBMODULE = re.compile(r"/\.git/(?:.*/)?modules/")
SKIP = {"node_modules", ".venv", ".cache", ".git"}


def git(directory: str, *args: str) -> str | None:
    """The stripped output of one git command; None when git fails or takes too long."""
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    try:
        done = subprocess.run(
            ["git", "-C", directory, *args],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=GIT_TIMEOUT,
            env=env,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.rstrip("\n") if done.returncode == 0 else None


def count(directory: str, *revs: str) -> int | None:
    """How many commits ``revs`` select; None when git could not tell."""
    out = git(directory, "rev-list", "--count", *revs)
    return int(out) if out else None


def find_repos(roots: list[str], exclude: list[str]) -> dict[str, str]:
    """Common git dir -> one checkout, for every repo under ``roots`` (submodules are pinned by
    their superproject and left out)."""
    skip = SKIP | set(exclude)
    found: dict[str, str] = {}
    for root in (os.path.expanduser(item).rstrip("/") + "/" for item in roots):
        for directory, dirs, files in os.walk(root):
            if ".git" in dirs or ".git" in files:
                common = git(directory, "rev-parse", "--path-format=absolute", "--git-common-dir")
                if common and not SUBMODULE.search(common):
                    found.setdefault(os.path.realpath(common), directory)
            depth = directory[len(root) :].count("/") + 1
            dirs[:] = [] if depth > MAX_DEPTH else [name for name in dirs if name not in skip]
    return found


def _base(directory: str) -> str | None:
    for ref in ("origin/dev", "origin/main", "origin/master"):
        if git(directory, "rev-parse", "--verify", "--quiet", ref):
            return ref
    return None


def _in_desk(line: str) -> bool:
    return line[3:].strip('"').startswith("desk/")


def _worktrees(directory: str, base: str | None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in (git(directory, "worktree", "list", "--porcelain") or "").splitlines():
        if not line.startswith("worktree "):
            continue
        path = line[len("worktree ") :]
        if not os.path.isdir(path):
            rows.append({"path": path, "missing": True})
            continue
        status = git(path, "status", "--porcelain")
        if git(path, "rev-parse", "--is-inside-work-tree") != "true":
            continue
        lines = (status or "").splitlines()
        rows.append(
            {
                "path": path,
                "branch": git(path, "branch", "--show-current") or "",
                "head": git(path, "rev-parse", "--verify", "--quiet", "HEAD") or "",
                "dirty": None if status is None else len(lines),
                "dirty_desk": sum(_in_desk(item) for item in lines),
                "only_here": count(path, "HEAD", "--not", "--remotes"),
                "outside_base": count(path, "HEAD", f"^{base}") if base else None,
            }
        )
    return rows


def _branches(directory: str, base: str | None) -> list[dict[str, Any]]:
    rows = []
    fields = "--format=%(refname:short) %(objectname) %(committerdate:short)"
    listing = git(directory, "for-each-ref", fields, "refs/heads")
    for line in (listing or "").splitlines():
        name, head, date = line.split(" ")
        outside = count(directory, head, f"^{base}") if base else None
        if outside != 0:
            rows.append(
                {
                    "name": name,
                    "head": head,
                    "date": date,
                    "outside_base": outside,
                    "only_here": count(directory, head, "--not", "--remotes"),
                }
            )
    return rows


def _notes(folder: str) -> int:
    return sum(name.endswith(".md") and name != "Board.md" for _, _, names in os.walk(folder) for name in names)


def _desk(main: str, base: str | None) -> dict[str, Any] | None:
    desk = os.path.join(main, "desk")
    if not os.path.isdir(desk):
        return None
    folder = os.path.join(desk, "tasks")
    names = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
    tasks = [name[:-3] for name in names if name.endswith(".md") and name != "Board.md"]
    trailers = git(main, "log", base or "HEAD", "--format=%(trailers:key=Task-Id,valueonly,separator=%x2c)") or ""
    integrated = set(re.split(r"[\s,]+", trailers))
    return {
        "tasks": len(tasks),
        "integrated": [task for task in tasks if task in integrated],
        "inbox": _notes(os.path.join(desk, "inbox")),
    }


def probe(found: tuple[str, str]) -> dict[str, Any]:
    """Everything ``deskops sync`` needs to know about one repo."""
    common, directory = found
    base = _base(directory)
    worktrees = _worktrees(directory, base)
    main = next((row["path"] for row in worktrees if not row.get("missing")), directory)
    return {
        "common": common,
        "path": main,
        "remote": git(directory, "remote", "get-url", "origin") or "",
        "email": git(directory, "config", "user.email") or "",
        "base": (base or "").removeprefix("origin/"),
        "worktrees": worktrees,
        "branches": _branches(directory, base),
        "stashes": len((git(directory, "stash", "list") or "").splitlines()),
        "desk": _desk(main, base),
    }


def main(raw: str) -> None:
    """Probe what ``raw`` (JSON with ``roots`` and ``exclude``) asks for and print it as JSON."""
    request = json.loads(raw)
    missing = [root for root in request["roots"] if not os.path.isdir(os.path.expanduser(root))]
    found = find_repos(request["roots"], request.get("exclude") or [])
    with ThreadPoolExecutor(WORKERS) as pool:
        repos = list(pool.map(probe, sorted(found.items())))
    print(json.dumps({"repos": repos, "missing_roots": missing}))


if __name__ == "__main__":
    main(sys.argv[1])
