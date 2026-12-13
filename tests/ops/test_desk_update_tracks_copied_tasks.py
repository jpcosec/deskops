"""``desk update`` trackea los TaskDoc que aparecen en ``desk/tasks/`` sin pasar por ``add task``.

Una tarea copiada desde otro desk (o escrita a mano en ``desk/tasks/``) no la cubre
ningún include declarado: antes de este arreglo ``desk update`` decía «Desk is up to
date.» mientras ``doctor`` alertaba del documento sin trackear, y la tarea solo
entraba en el store con un ``sldb docs track`` manual bajo el modelo del origen.
Ahora el dry-run la reporta como pendiente y ``--apply`` la trackea bajo el modelo
que su propio ``task_type`` selecciona entre los tipos registrados del desk.
"""

from __future__ import annotations

import contextlib
import io
import re
import shutil
import subprocess
from pathlib import Path


def _run(argv: list[str]) -> tuple[int, str]:
    from deskops.surfaces.cli.main import main as deskops_main

    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = deskops_main(argv)
    return code, out.getvalue()


def _run_sldb(argv: list[str]) -> tuple[int, str]:
    from sldb.cli import main as sldb_main

    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = sldb_main(argv)
    return code, out.getvalue()


def _init_desk(root: Path) -> None:
    root.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True, capture_output=True, text=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True, capture_output=True)
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    subprocess.run(["git", "add", "seed.txt"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-q", "-m", "seed"], cwd=root, check=True, capture_output=True)
    code, out = _run(["init", str(root)])
    assert code == 0, out


def _tracked_model(store: Path, task_id: str) -> str:
    code, out = _run_sldb(["docs", "list", "--store", str(store)])
    assert code == 0, out
    match = re.search(rf"- {re.escape(task_id)} \((\w+)\) ->", out)
    assert match, f"{task_id} no aparece trackeada en el store:\n{out}"
    return match.group(1)


def test_desk_update_tracks_a_task_copied_into_desk_tasks(tmp_path: Path) -> None:
    src = tmp_path / "src"
    dest = tmp_path / "dest"
    _init_desk(src)
    _init_desk(dest)

    # Una tarea task.docs creada en el origen y copiada tal cual al destino:
    # nunca pasa por `add task` en el desk que la recibe.
    code, out = _run(
        [
            "add",
            "task",
            "--root",
            str(src),
            "--title",
            "Tarea copiada de documentos",
            "--goal",
            "goal copiado",
            "--scope",
            "alcance copiado",
            "--validation",
            "pytest -q",
            "--task-type",
            "task.docs",
        ]
    )
    assert code == 0, out
    task_id = re.search(r"Created task bundle (\S+)", out).group(1)  # type: ignore[union-attr]
    rel = f"desk/tasks/{task_id}.md"
    shutil.copy2(src / rel, dest / rel)

    # Sin trackear, desk update no puede decir «up to date»: la reporta pendiente.
    code, out = _run(["desk", "update", "--root", str(dest)])
    assert code == 1, out
    assert rel in out, out
    assert "Desk is up to date." not in out

    # --apply la trackea con su modelo (el que fija task_type, no el genérico)
    # y el board, vista calculada sobre los TaskDoc trackeados, la muestra.
    code, out = _run(["desk", "update", "--root", str(dest), "--apply"])
    assert code == 0, out
    assert f"Tracked {rel} as TaskDocsDoc." in out, out
    assert _tracked_model(dest / ".sldb", task_id) == "TaskDocsDoc"

    code, board = _run(["view", "board", "--root", str(dest)])
    assert code == 0, board
    assert task_id in board

    code, out = _run(["desk", "update", "--root", str(dest)])
    assert code == 0, out
    assert "Desk is up to date." in out

    code, doctor = _run(["doctor", "--root", str(dest)])
    assert code == 0, doctor
    assert "Not tracked yet" not in doctor
