"""Escenarios del núcleo (W3/N6): el cierre se evalúa desde el nodo real de la tarea.

W3: ``closeout commit`` evalúa la arista ``task_completes`` completa (nodo y
condición) desde el ``current_node`` real; una tarea en ejecución (o en testing)
no cierra: primero debe tomar ``task_hands_to_closeout``. N6: los prompts
generados del tester y del coordinador ordenan tomar esa arista.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from activation_receipts import accept_receipts  # noqa: E402
from test_closeout_evidence_receipts import _desk, _git, _run  # noqa: E402


def _route(root: Path, task_id: str) -> None:
    from deskops import doc_access
    from deskops.models import BoardDoc

    board = root / "desk" / "tasks" / "Board.md"
    payload = doc_access.read_doc(board, BoardDoc)
    rel = f"desk/tasks/{task_id}.md"
    if rel not in (payload.get("tasks") or []):
        payload["tasks"] = [*(payload.get("tasks") or []), rel]
        doc_access.write_doc(root, board, BoardDoc, payload)


def _commit(root: Path, task_id: str) -> tuple[int, str]:
    return _run(
        [
            "closeout",
            "commit",
            "--task",
            task_id,
            "--no-run",
            "--reason",
            "escenario W3",
            "--paths",
            "desk",
            "--root",
            str(root),
        ]
    )


def test_w3_una_tarea_en_ejecucion_no_cierra_con_los_recibos_aceptados(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = _desk(root)
    _route(root, task_id)
    code, out = _run(["closeout", "verify", "--task", task_id, "--root", str(root)])
    assert code == 0, out
    before = _git(root, "rev-parse", "HEAD")

    code, out = _commit(root, task_id)

    assert code == 1, out
    assert "task_completes" in out and "task_hands_to_closeout" in out
    assert (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert _git(root, "rev-parse", "HEAD") == before


def test_w3_una_tarea_en_testing_no_cierra_sin_tomar_task_hands_to_closeout(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = _desk(root)
    _route(root, task_id)
    accept_receipts(root, task_id)
    code, out = _run(["advance", "task", task_id, "--root", str(root)])
    assert code == 0, out
    code, out = _run(["closeout", "verify", "--task", task_id, "--root", str(root)])
    assert code == 0, out

    code, out = _commit(root, task_id)

    assert code == 1, out
    assert "task_completes" in out and "task_hands_to_closeout" in out
    assert (root / "desk" / "tasks" / f"{task_id}.md").exists()


def test_w3_tras_tomar_task_hands_to_closeout_la_tarea_si_cierra(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = _desk(root)
    _route(root, task_id)
    accept_receipts(root, task_id)
    for _ in range(2):  # execution -> testing -> closeout (task_hands_to_closeout)
        code, out = _run(["advance", "task", task_id, "--root", str(root)])
        assert code == 0, out
    code, out = _run(["closeout", "verify", "--task", task_id, "--root", str(root)])
    assert code == 0, out

    code, out = _commit(root, task_id)

    assert code == 0, out
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()


def test_n6_los_prompts_del_tester_y_del_coordinador_piden_task_hands_to_closeout() -> None:
    from deskops.prompt_view import delivery_instructions as _base_instructions
    from deskops.runtime.scion import _render_coordinator_agents_md, _render_tester_agents_md

    assert "task_hands_to_closeout" in _base_instructions("tester", "task-x")
    assert "task_hands_to_closeout" in _render_tester_agents_md("role-tester", "claude", None, None)
    assert "task_hands_to_closeout" in _render_coordinator_agents_md("role-supervisor", "claude", None, None)
