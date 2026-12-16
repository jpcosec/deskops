"""`edit` avisa los tags derivados que descarta, en el paquete viejo y en deskops2.

Prueba por CLI (proceso): con `--format json` el resultado trae `dropped_tags` con cada tag
y su razón; sin tags descartados la lista va vacía. Corre con `DESKOPS_IMPL=viejo` o `nuevo`.
"""

from __future__ import annotations

import json

from conftest import Desk

REASON = "derived from the model's own tags"


def _dropped(desk: Desk, task_id: str, tags: str) -> list[dict]:
    result = desk.run("edit", "task", task_id, "tags", tags, "--format", "json")
    return json.loads(result.stdout)["dropped_tags"]


def test_edit_tags_reports_each_derived_tag_it_drops(desk: Desk) -> None:
    task_id = desk.add_task("Tags", task_type="task.code")

    dropped = _dropped(desk, task_id, '["workspace:desk","artifact:task"]')

    assert dropped == [
        {"tag": "workspace:desk", "reason": REASON},
        {"tag": "artifact:task", "reason": REASON},
    ]


def test_edit_tags_drops_nothing_when_none_is_derived(desk: Desk) -> None:
    task_id = desk.add_task("Sin tags", task_type="task.code")

    assert _dropped(desk, task_id, "[]") == []
