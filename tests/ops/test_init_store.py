"""Ejemplo de la capa ops: operación contra un repo git temporal.

`deskops init` sobre la fixture `git_repo` deja un store que
`sldb stores check` acepta. Convención en `tests/README.md`.
"""

from __future__ import annotations

import contextlib
import io
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_init_deja_un_store_que_sldb_stores_check_acepta(git_repo: Path) -> None:
    from deskops.surfaces.cli.main import main as deskops_main
    from sldb.cli import main as sldb_main

    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = deskops_main(["init", str(git_repo)])
    assert code == 0, out.getvalue()
    assert (git_repo / ".sldb" / "store.yaml").is_file()

    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        check = sldb_main(
            ["stores", "check", "--store", str(git_repo / ".sldb"), "--pythonpath", str(REPO_ROOT)]
        )
    assert check == 0
