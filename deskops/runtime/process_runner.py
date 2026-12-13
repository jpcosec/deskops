"""The subprocess adapter behind core's ``ProcessRunner`` protocol (layer R1)."""

from __future__ import annotations

import subprocess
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
    ) -> ProcessResult:
        """Run ``argv`` in ``cwd`` capturing text output; a timeout is reported, not raised."""
        try:
            done = subprocess.run(
                argv,
                cwd=cwd,
                input=input,
                stdin=subprocess.DEVNULL if stdin_devnull else None,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            detail = ""
            if isinstance(exc.stderr, bytes):
                detail = exc.stderr.decode(errors="replace")
            elif isinstance(exc.stderr, str):
                detail = exc.stderr
            return ProcessResult(None, "", detail, timed_out=True)
        return ProcessResult(done.returncode, done.stdout or "", done.stderr or "")
