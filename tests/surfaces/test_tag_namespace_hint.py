"""A tag from an undeclared namespace is refused at once, naming the deskops command that declares it.

ftcourier 2026-12-15: a task tag `ruta-critica:1` blocked the task's later edits and the namespace
was declared by hand in .sldb/store.yaml. Today the tag is refused when it is written (the task
stays editable) and the error names `deskops atoms add-namespace`, which declares it.
"""

from __future__ import annotations

from pathlib import Path

from deskops.surfaces.cli.main import main


def _new_task(root: Path) -> str:
    args = ["add", "task", "--root", str(root), "--title", "Ruta", "--goal", "g", "--scope", "s"]
    assert main([*args, "--validation", "v", "--task-type", "task.code"]) == 0
    return "task-ruta"


def test_undeclared_tag_namespace_is_refused_naming_add_namespace(lifecycle_desk: Path, capsys) -> None:
    root = lifecycle_desk
    task = _new_task(root)
    capsys.readouterr()

    assert main(["edit", "task", task, "tags", '["ruta-critica:1"]', "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert "rules/builtin:tag_namespace:ruta-critica" in err
    assert "deskops atoms add-namespace ruta-critica" in err

    # The refused tag left the task editable.
    assert main(["edit", "task", task, "goal", "g2", "--root", str(root)]) == 0

    declare = ["atoms", "add-namespace", "ruta-critica", "--root", str(root), "--meaning", "Prioridad"]
    assert main([*declare, "--use-when", "Bloquea el hito", "--do-not-use-when", "Prioridad general"]) == 0
    assert main(["edit", "task", task, "tags", '["ruta-critica:1"]', "--root", str(root)]) == 0
    assert "ruta-critica:1" in (root / "desk" / "tasks" / f"{task}.md").read_text(encoding="utf-8")
