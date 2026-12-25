"""C7 `deskops listen`: run the hooks the store's writes fire.

Document hooks are the models' own (``__hooks__ = [{name, on, when, run}]``); sldb says which
ones fire (``sldb.api.hooks_due``) and never runs them. Anchor hooks are the desk's:
``anchor_hooks = [{name, states, run}]`` in desk/config.json, fired by the
``sldb.anchor.<state>`` events sldb publishes when anchored code changes. Each ``run`` is split
with shlex and runs without a shell; a failing hook does not stop the others. The cursor lives
in .sldb/runtime/ (not in git), so a second listen only sees what came after.
"""

from __future__ import annotations

import os
import shlex
import subprocess
import time
from pathlib import Path
from typing import Any

from sldb.api import events, hooks_due

from ._comun import _config
from .interface import OperationError, _operation, _store

CURSOR = Path(".sldb") / "runtime" / "deskops-listen.cursor"


def _run(root: Path, hook: str, command: str, env: dict[str, str], timeout: int) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            shlex.split(command), cwd=root, env={**os.environ, **env}, capture_output=True, text=True, timeout=timeout
        )
        code, tail = proc.returncode, (proc.stderr or proc.stdout).strip()[-300:]
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        code, tail = None, str(exc)[-300:]
    return {"hook": hook, "run": command, "returncode": code, "output": tail}


def _anchor_firings(root: Path, desde: str | None) -> list[tuple[str, str, dict[str, str]]]:
    hooks = [hook for hook in _config(root).get("anchor_hooks") or [] if isinstance(hook, dict)]
    if not hooks:
        return []
    fired = []
    for event in events(_store(root), desde=desde)["events"]:
        if not str(event.get("type", "")).startswith("sldb.anchor."):
            continue
        state = event["type"].rsplit(".", 1)[1]
        anchor = str(event.get("subject") or "")
        for hook in hooks:
            if state in (hook.get("states") or []):
                command = str(hook.get("run") or "").replace("{anchor}", anchor).replace("{state}", state)
                env = {
                    "DESKOPS_HOOK": str(hook.get("name") or ""),
                    "DESKOPS_SUBJECT": anchor,
                    "DESKOPS_EVENT": event["type"],
                }
                fired.append((str(hook.get("name") or ""), command, env))
    return fired


def _pass(root: Path, desde: str | None, timeout: int) -> tuple[list[dict[str, Any]], str]:
    """Run what fired after ``desde``; return the results and the new cursor."""
    due = hooks_due(_store(root), desde=desde, pythonpath=str(root))
    ran = [
        _run(
            root,
            firing["hook"],
            firing["run"],
            {
                "DESKOPS_HOOK": firing["hook"],
                "DESKOPS_SUBJECT": firing["subject"],
                "DESKOPS_MODEL": firing["model"],
                "DESKOPS_NAME": firing["name"],
                "DESKOPS_EVENT": firing["type"],
            },
            timeout,
        )
        for firing in due["firings"]
    ]
    ran += [_run(root, name, command, env, timeout) for name, command, env in _anchor_firings(root, desde)]
    return ran, due["cursor"]


@_operation(writes=True, cli=("listen",), surfaces=("cli",))
def listen(
    *, once: bool = False, from_start: bool = False, interval: float = 5.0, timeout: int = 120, root: str = "."
) -> dict[str, Any]:
    """Run the hooks the store's writes fire: the models' __hooks__ and the desk's anchor_hooks.

    ``once`` processes what is pending and returns; otherwise it keeps listening every
    ``interval`` seconds. The first listen of a desk starts from now unless ``from_start``.
    """
    if not once and interval <= 0:
        raise OperationError("listen: --interval has to be positive")
    root_path = Path(root).resolve()
    cursor_file = root_path / CURSOR
    cursor_file.parent.mkdir(parents=True, exist_ok=True)
    desde = cursor_file.read_text(encoding="utf-8").strip() if cursor_file.is_file() else None
    if desde is None and not from_start:  # a new listener starts at the present, not at history
        desde = hooks_due(_store(root_path), desde=None, pythonpath=str(root_path))["cursor"]
        cursor_file.write_text(desde, encoding="utf-8")
        if once:
            return {"ran": [], "cursor": desde, "started": True}
    ran: list[dict[str, Any]] = []
    while True:
        batch, desde = _pass(root_path, desde, timeout)
        cursor_file.write_text(desde, encoding="utf-8")
        ran += batch
        if once:
            return {"ran": ran, "cursor": desde, "started": False}
        for item in batch:
            print(f"{item['hook']}: {item['returncode']}", flush=True)
        time.sleep(interval)
