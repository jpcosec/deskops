"""Execution of lifecycle post-hooks, behind core's ``HookRunner`` protocol (layer R1).

The decision of what a hook is, its log path and its failure record stay in
``deskops.core.lifecycle_hooks``; running the commands (and writing their log) is the
effect implemented here.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from deskops.core.lifecycle import Hook, Transition
from deskops.core.lifecycle_hooks import HookFailure, log_path


def _text(value: str | bytes | None) -> str:
    """Captured output as text (bytes decode lossily; ``None`` is empty)."""
    if value is None:
        return ""
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else value


def run_hooks(
    root: Path, task_id: str, transition: Transition, target: str, hooks: tuple[Hook, ...]
) -> HookFailure | None:
    """Run ``hooks`` in order; None when all succeed, else the failure of the first that did not."""
    if not hooks:
        return None
    root = root.resolve()
    rel_log = log_path(task_id, transition.relation_type)
    log = root / rel_log
    log.parent.mkdir(parents=True, exist_ok=True)
    env = {
        **os.environ,
        "DESKOPS_ROOT": str(root),
        "DESKOPS_TASK_ID": task_id,
        "DESKOPS_TRANSITION": transition.relation_type,
        "DESKOPS_FROM_NODE": transition.source,
        "DESKOPS_TO_NODE": target,
    }
    with log.open("w", encoding="utf-8") as handle:
        for hook in hooks:
            exit_code: int | None
            stdout = stderr = ""
            try:
                done = subprocess.run(
                    list(hook.run), cwd=root, env=env, capture_output=True, timeout=hook.timeout, check=False
                )
                exit_code, stdout, stderr = done.returncode, _text(done.stdout), _text(done.stderr)
                result = f"exit {exit_code}"
            except subprocess.TimeoutExpired as exc:
                exit_code, stdout, stderr = None, _text(exc.stdout), _text(exc.stderr)
                result = f"timeout tras {hook.timeout} s"
            except OSError as exc:
                exit_code, stderr = 127, f"{exc}\n"
                result = f"exit {exit_code}"
            handle.write(
                f"== hook {hook.name}\nrun: {list(hook.run)}\nresult: {result}\n--- stdout\n{stdout}\n--- "
                f"stderr\n{stderr}\n"
            )
            handle.flush()
            if exit_code != 0:
                return HookFailure(hook.name, exit_code, hook.timeout, rel_log.as_posix())
    return None
