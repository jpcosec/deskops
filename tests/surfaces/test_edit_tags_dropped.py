"""`edit` avisa los tags que el modelo descarta por ser derivados de sus propios tags.

El modelo de la tarea declara `__semantics__` (`workspace.desk`, `type.workflow.task`); un tag
plano que los repite (`workspace:desk`, `artifact:task`) se descarta a propósito. Antes `edit`
respondía «Updated» sin decir nada. Ahora la salida (texto y `--format json`) nombra cada tag
descartado con su razón en `dropped_tags`.
"""

from __future__ import annotations

import json
from pathlib import Path

from deskops.surfaces.cli.main import main


def _new_task(root: Path) -> str:
    args = ["add", "task", "--root", str(root), "--title", "Tags", "--goal", "g", "--scope", "s"]
    assert main([*args, "--validation", "v", "--task-type", "task.code"]) == 0
    return "task-tags"


def test_edit_tags_reports_the_derived_tags_it_drops(lifecycle_desk: Path, capsys) -> None:
    root = lifecycle_desk
    task = _new_task(root)
    capsys.readouterr()

    assert main(["edit", "task", task, "tags", '["workspace:desk","artifact:task"]', "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "Updated task" in out
    assert "Dropped tag 'workspace:desk': derived from the model's own tags" in out
    assert "Dropped tag 'artifact:task': derived from the model's own tags" in out
    assert "tags: []" in (root / "desk" / "tasks" / f"{task}.md").read_text(encoding="utf-8")


def test_edit_tags_json_carries_dropped_tags_with_reason(lifecycle_desk: Path, capsys) -> None:
    root = lifecycle_desk
    task = _new_task(root)
    capsys.readouterr()

    code = main(
        ["edit", "task", task, "tags", '["workspace:desk","artifact:task"]', "--root", str(root), "--format", "json"]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["dropped_tags"] == [
        {"tag": "workspace:desk", "reason": "derived from the model's own tags"},
        {"tag": "artifact:task", "reason": "derived from the model's own tags"},
    ]


def test_edit_without_dropped_tags_says_nothing_extra(lifecycle_desk: Path, capsys) -> None:
    root = lifecycle_desk
    task = _new_task(root)
    capsys.readouterr()

    assert main(["edit", "task", task, "tags", "[]", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "Dropped tag" not in out
