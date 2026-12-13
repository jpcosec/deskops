"""La receta «fusionar dos desks» del manual, ejecutada sobre dos desks sintéticos.

``docs/operator-manual.md`` (§ «Merge two desks into one») documenta la fusión
de dos desks sin comando ``desk merge``: el desk que sobrevive conserva su
board, sus rituales, su pills.md, sus semillas y su identidad, y del otro desk
entran solo los documentos sin colisión (tareas, pills y átomos propios),
trackeados con ``desk update --apply`` y —para las tareas, que ningún include
cubre— con ``sldb docs track`` bajo el modelo que el store de origen declara.

Este test crea dos desks con ``deskops init``, les añade una tarea a cada uno
y documentos propios con ids únicos al desk absorbido (una pill, un átomo con
un namespace de tags propio), sigue los pasos de la receta y comprueba que
ningún board se pierde: las tareas de los dos desks aparecen en el board
resultante y ``doctor`` no da errores nuevos respecto de la línea base previa
a la fusión.
"""

from __future__ import annotations

import contextlib
import io
import re
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MANUAL = REPO_ROOT / "docs" / "operator-manual.md"

# Colisiones de andamiaje que la receta debe nombrar, con qué se hace con cada una.
COLLISIONS_NAMED_IN_THE_RECIPE = [
    "board-001",
    "ritual-execution",
    "desk/lifecycle/",
    "contexts-pills",
    "desk/contexts/pills.md",
    "atom-",
    "tag_namespaces:",
    "store.yaml",
    "project_identity",
    "whoami --set",
    "desk update --apply",
    "docs track",
    "deskops retire",
]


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


def _git(root: Path, *argv: str) -> None:
    subprocess.run(["git", *argv], cwd=root, check=True, capture_output=True, text=True)


def _init_desk(root: Path) -> None:
    root.mkdir(parents=True)
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    _git(root, "add", "seed.txt")
    _git(root, "commit", "-q", "-m", "seed")
    code, out = _run(["init", str(root)])
    assert code == 0, out


def _add_task(root: Path, title: str) -> str:
    code, out = _run(
        [
            "add",
            "task",
            "--root",
            str(root),
            "--title",
            title,
            "--goal",
            "goal de la receta",
            "--scope",
            "alcance de la receta",
            "--validation",
            "pytest -q",
        ]
    )
    assert code == 0, out
    return re.search(r"Created task bundle (\S+)", out).group(1)  # type: ignore[union-attr]


def _doctor(root: Path) -> tuple[int, str]:
    return _run(["doctor", "--root", str(root)])


def _tracked_model(store: Path, task_id: str) -> str:
    code, out = _run_sldb(["docs", "list", "--store", str(store)])
    assert code == 0, out
    match = re.search(rf"- {re.escape(task_id)} \((\w+)\) ->", out)
    assert match, f"{task_id} no aparece en el store de origen:\n{out}"
    return match.group(1)


def test_manual_names_every_scaffolding_collision() -> None:
    text = MANUAL.read_text(encoding="utf-8")
    section = text.split("### Merge two desks into one", 1)[1].split("### Desk-only changes", 1)[0]
    for collision in COLLISIONS_NAMED_IN_THE_RECIPE:
        assert collision in section, f"la receta no nombra la colisión {collision!r}"


def test_merging_two_synthetic_desks_keeps_both_boards_tasks(tmp_path: Path) -> None:
    dest = tmp_path / "dest"
    src = tmp_path / "src"
    _init_desk(dest)
    _init_desk(src)

    dest_task = _add_task(dest, "Tarea del destino")
    src_task = _add_task(src, "Tarea del origen")

    # Documentos propios del origen, con ids únicos: una pill, un namespace de
    # tags propio y un átomo que lo usa.
    code, out = _run(
        [
            "add",
            "pill",
            "--root",
            str(src),
            "--title",
            "Pill del origen",
            "--what",
            "w",
            "--why",
            "y",
            "--when",
            "cuando",
            "--where",
            "donde",
            "--how",
            "como",
            "--how-not",
            "no asi",
        ]
    )
    assert code == 0, out
    src_pill_file = re.search(r"Path: .*/desk/contexts/(\S+\.md)", out)
    assert src_pill_file, out

    code, out = _run(
        [
            "atoms",
            "add-namespace",
            "beta",
            "--root",
            str(src),
            "--meaning",
            "Namespace beta de la receta",
            "--use-when",
            "cuando suena a beta",
            "--do-not-use-when",
            "siempre",
            "--example",
            "beta:uno",
        ]
    )
    assert code == 0, out

    code, out = _run(
        [
            "add",
            "atom",
            "--root",
            str(src),
            "--title",
            "Atom del origen",
            "--five-wh-one-plus",
            "what",
            "--answer",
            "respuesta del origen",
            "--tags",
            "beta:uno",
        ]
    )
    assert code == 0, out
    src_atom_file = re.search(r"Path: .*/desk/atoms/(\S+\.md)", out)
    assert src_atom_file, out

    # Línea base previa a la fusión: el destino está sano.
    baseline_code, baseline = _doctor(dest)
    assert baseline_code == 0, baseline
    assert "Desk is healthy. No issues found." in baseline

    # --- La receta, paso a paso ---

    # 1. Identidad: manda la del destino; aquí se elige la identidad fusionada.
    code, out = _run(["repo", "whoami", "--set", "merged-desk", "--root", str(dest)])
    assert code == 0, out
    assert '"project_identity": "merged-desk"' in (dest / "desk" / "config.json").read_text(encoding="utf-8")

    # 2. Namespaces de tags propios del origen, declarados en el destino antes
    #    de copiar documentos que los usan.
    code, out = _run(
        [
            "atoms",
            "add-namespace",
            "beta",
            "--root",
            str(dest),
            "--meaning",
            "Namespace beta de la receta",
            "--use-when",
            "cuando suena a beta",
            "--do-not-use-when",
            "siempre",
            "--example",
            "beta:uno",
        ]
    )
    assert code == 0, out

    # 4. Se copian solo los documentos sin colisión de andamiaje: ni el Board
    #    (board-001 en ambos), ni pills.md, ni rituales, ni semillas de
    #    lifecycle, ni config.json, ni store.yaml cruzan de desk.
    for rel in (
        f"desk/tasks/{src_task}.md",
        f"desk/contexts/{src_pill_file.group(1)}",
        f"desk/atoms/{src_atom_file.group(1)}",
    ):
        shutil.copy2(src / rel, dest / rel)

    # 5. Trackeo: desk update registra los includes declarados (la pill y el
    #    átomo copiados); la tarea copiada no la cubre ningún include, así que
    #    se trackea con el modelo que declara el store de origen.
    code, out = _run(["desk", "update", "--root", str(dest), "--apply"])
    assert code == 0, out
    model_in_src = _tracked_model(src / ".sldb", src_task)
    code, out = _run_sldb(
        ["docs", "track", f"desk/tasks/{src_task}.md", "--model", model_in_src, "--store", str(dest / ".sldb")]
    )
    assert code == 0, out

    # 8. Verificación contra la línea base: sin errores nuevos, y el board
    #    (vista calculada) lista las tareas de los dos desks.
    code, out = _doctor(dest)
    assert code == 0, out
    assert "Desk is healthy. No issues found." in out

    code, board = _run(["view", "board", "--root", str(dest)])
    assert code == 0, board
    assert dest_task in board
    assert src_task in board

    code, tasks = _run(["list", "tasks", "--root", str(dest)])
    assert code == 0, tasks
    assert dest_task in tasks and src_task in tasks

    code, pills = _run(["list", "pills", "--root", str(dest)])
    assert code == 0, pills
    assert "pill-del-origen" in pills

    code, atoms = _run(["list", "atoms", "--root", str(dest)])
    assert code == 0, atoms
    assert "atom-atom-del-origen" in atoms
