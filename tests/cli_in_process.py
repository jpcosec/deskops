"""The deskops CLI run inside the test process, with the shape of ``subprocess.run``.

A ``python -m deskops`` per call costs about 2.8 s in the suite (measured on tests/ops,
2026-12-15): 0.8 s importing deskops and sldb, the rest reading and composing the store
again from nothing. In process the imports are paid once and the store's index and caches
stay warm between calls, so sldb only rereads what changed. Tests whose subject is the
process itself (the console entry point, the resident, exit codes of the interpreter) keep
their subprocess.
"""

from __future__ import annotations

import contextlib
import io
import os
import subprocess
from collections.abc import Mapping
from pathlib import Path


def deskops(cwd: Path, *argv: str, env: Mapping[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    """``deskops <argv>`` run in process from ``cwd``: returncode, stdout and stderr like a subprocess."""
    from deskops.surfaces.cli.main import main

    out, err = io.StringIO(), io.StringIO()
    previous_cwd = Path.cwd()
    previous_env = dict(os.environ)
    try:
        os.chdir(cwd)
        if env is not None:
            os.environ.clear()
            os.environ.update(env)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main(list(argv))
            except SystemExit as exit_:
                code = exit_.code if isinstance(exit_.code, int) else (0 if exit_.code is None else 1)
                if exit_.code not in (None, 0) and not isinstance(exit_.code, int):
                    err.write(f"{exit_.code}\n")
    finally:
        os.chdir(previous_cwd)
        if env is not None:
            os.environ.clear()
            os.environ.update(previous_env)
    return subprocess.CompletedProcess(["deskops", *argv], int(code or 0), out.getvalue(), err.getvalue())
