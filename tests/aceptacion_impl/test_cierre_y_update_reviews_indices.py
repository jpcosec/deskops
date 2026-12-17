"""`desk update --apply` deja funcionando a `advance` tras reescribir una arista del ciclo de vida."""

from __future__ import annotations

import re

from conftest import Desk
from test_spec_reconstruccion import _fake_review


def test_update_apply_restores_a_lifecycle_edge_so_advance_works(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    task = desk.add_task("Tarea con arista perdida", task_type="task.docs")
    _fake_review(desk, task, "preflight", fake_pi_env)
    edge = desk.root / "desk" / "lifecycle" / "execution-task_hands_to_testing.md"
    assert edge.is_file()
    original = edge.read_text(encoding="utf-8")
    edge.write_text(original.replace("RitualDoc:ritual-testing", "RitualDoc:ritual-nowhere"), encoding="utf-8")

    desk.run("desk", "update", "--apply", expect=None)
    assert edge.read_text(encoding="utf-8") == original
    advanced = desk.run("advance", "task", task)
    assert "No lifecycle transition leaves" not in advanced.stdout + advanced.stderr
    assert re.search(r"(?i)current[ _]node: ritual-testing", advanced.stdout)
