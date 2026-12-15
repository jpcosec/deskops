"""The subprocess adapter behind core's ``ProcessRunner`` protocol (layer R1)."""

from __future__ import annotations

import os
import signal
import subprocess
from collections.abc import Mapping
from pathlib import Path

from deskops.core.effects import ProcessResult


class SubprocessRunner:
    """Run argv with ``subprocess``, returning core's ``ProcessResult`` instead of raising on timeout."""

    def run(
        self,
        argv: list[str],
        *,
        cwd: Path | None = None,
        input: str | None = None,
        stdin_devnull: bool = False,
        timeout: int | None = None,
        env: Mapping[str, str] | None = None,
    ) -> ProcessResult:
        """Run ``argv`` in ``cwd`` capturing text output; a timeout is reported, not raised.

        The child starts its own session/process group, so on timeout the whole
        group is killed, not just the direct child: a grandchild the child
        spawned (e.g. a nested ``closeout verify``) cannot be orphaned and
        keep running (and re-spawning) after this run has already timed out.
        """
        process = subprocess.Popen(
            argv,
            cwd=cwd,
            env=dict(env) if env is not None else None,
            stdin=subprocess.DEVNULL if stdin_devnull else (subprocess.PIPE if input is not None else None),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        try:
            stdout, stderr = process.communicate(input=input, timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(process.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            stdout, stderr = process.communicate()
            return ProcessResult(None, stdout or "", stderr or "", timed_out=True)
        return ProcessResult(process.returncode, stdout or "", stderr or "")
