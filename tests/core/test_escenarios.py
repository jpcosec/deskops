"""Escenarios del núcleo (W3/N6, W5/N8): el cierre se evalúa desde el nodo real.

W3: ``closeout commit`` evalúa la arista ``task_completes`` completa (nodo y
condición) desde el ``current_node`` real; una tarea en ejecución (o en testing)
no cierra: primero debe tomar ``task_hands_to_closeout``. N6: los prompts
generados del tester y del coordinador ordenan tomar esa arista.

W5/N8: los cierres alternativos (``supersede``, ``resolved-by``, ``retire``)
toman su arista manual declarada (``superseded``, ``resolved-by``,
``legacy-resolved``) desde el nodo real, como ``task_completes``: si la
condición de la arista del desk no se cumple, no cierran aunque la evidencia
de la ruta sea válida, y ningún cierre escribe ``status`` directo. Camino de
transición: un desk sembrado antes de estas aristas (su grafo no las declara)
cierra igual que antes del cambio --juzgado por la condición empaquetada-- y
el cierre avisa cómo sembrarlas (``desk update --apply --only lifecycle``).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Estos escenarios W3/W5 ejercitan cierres que exigen commits git reales
# (evidencia de commit), así que quedan eximidos del ban autouse de
# subprocess de tests/core (ver tests/core/conftest.py y tests/README.md).
pytestmark = pytest.mark.allow_subprocess

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from activation_receipts import accept_receipts  # noqa: E402
from test_closeout_evidence_receipts import _desk, _git, _run  # noqa: E402


def _route(root: Path, task_id: str) -> None:
    from deskops.core import doc_access
    from deskops.core.models import BoardDoc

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


def _tamper_edge_condition(root: Path, aliased: str, condition: str) -> None:
    """Rewrite one lifecycle edge's condition in the desk's graph, through sldb."""
    import contextlib
    import io

    from sldb.cli import main as sldb_main

    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        code = sldb_main(
            ["fields", "update", f"docs/RelationDoc/{aliased}/condition", condition, "--store", str(root / ".sldb")]
        )
    assert not code, aliased


def test_w5_supersede_no_cierra_si_la_condicion_de_su_arista_no_se_cumple(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = _desk(root)
    _route(root, task_id)
    _tamper_edge_condition(root, "execution-superseded", 'status = "never"')
    before = _git(root, "rev-parse", "HEAD")

    code, out = _run(
        [
            "closeout",
            "supersede",
            "--task",
            task_id,
            "--reason",
            "el tema ya no existe",
            "--ref",
            before,
            "--root",
            str(root),
        ]
    )

    assert code == 1, out
    assert "superseded" in out and 'status = "never"' in out
    assert (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert _git(root, "rev-parse", "HEAD") == before


def test_w5_supersede_toma_la_arista_desde_testing_y_advance_no_la_toma(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = _desk(root)
    _route(root, task_id)
    accept_receipts(root, task_id)

    # La arista superseded es manual: advance toma task_activates, no el cierre.
    code, out = _run(["advance", "task", task_id, "--root", str(root)])
    assert code == 0, out
    task_text = (root / "desk" / "tasks" / f"{task_id}.md").read_text(encoding="utf-8")
    assert "current_node: ritual-testing" in task_text and "status: active" in task_text

    code, out = _run(
        [
            "closeout",
            "supersede",
            "--task",
            task_id,
            "--reason",
            "el tema ya no existe",
            "--ref",
            _git(root, "rev-parse", "HEAD"),
            "--root",
            str(root),
        ]
    )

    assert code == 0, out
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert _git(root, "log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)") == "superseded"


def test_w5_resolved_by_no_cierra_si_la_condicion_de_su_arista_no_se_cumple(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = _desk(root)
    _route(root, task_id)
    _tamper_edge_condition(root, "execution-resolved-by", 'status = "never"')
    before = _git(root, "rev-parse", "HEAD")

    code, out = _run(
        [
            "closeout",
            "resolved-by",
            "--task",
            task_id,
            "--reason",
            "entró por PR",
            "--ref",
            before,
            "--test",
            "tests/test_feature.py",
            "--root",
            str(root),
        ]
    )

    assert code == 1, out
    assert "resolved-by" in out and 'status = "never"' in out
    assert (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert _git(root, "rev-parse", "HEAD") == before


def _legacy_task(root: Path, task_id: str) -> None:
    """Leave the task as a pre-lifecycle resolved one: resolved, outside the lifecycle."""
    path = root / "desk" / "tasks" / f"{task_id}.md"
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text(
        "\n".join(
            "status: resolved"
            if line.startswith("status:")
            else "current_node: ''"
            if line.startswith("current_node:")
            else line
            for line in lines
        )
        + "\n",
        encoding="utf-8",
    )


def test_w5_retire_toma_la_arista_legacy_resolved(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = _desk(root)
    _route(root, task_id)
    _legacy_task(root, task_id)
    ref = _git(root, "rev-parse", "HEAD")

    code, out = _run(
        ["closeout", "retire", "--task", task_id, "--reason", "ya resuelta", "--ref", ref, "--root", str(root)]
    )

    assert code == 0, out
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert _git(root, "log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)") == "legacy-resolved"


def test_w5_retire_no_cierra_si_la_condicion_de_su_arista_no_se_cumple(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = _desk(root)
    _route(root, task_id)
    _legacy_task(root, task_id)
    _tamper_edge_condition(root, "execution-legacy-resolved", 'status = "never"')
    before = _git(root, "rev-parse", "HEAD")

    code, out = _run(
        ["closeout", "retire", "--task", task_id, "--reason", "ya resuelta", "--ref", before, "--root", str(root)]
    )

    assert code == 1, out
    assert "legacy-resolved" in out and 'status = "never"' in out
    assert (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert _git(root, "rev-parse", "HEAD") == before


# ------------------------------------------------------- camino de transición
#
# Un desk sembrado antes de las aristas de cierre alternativo no las declara en
# su grafo. Sin el camino de transición esos cierres eran refusados ("does not
# leave ... run 'desk update --apply'") y el cierre quedaba roto en todo desk
# existente; con él, cierran como antes del cambio y avisan cómo sembrarlas.

_ALTERNATIVE_CLOSE_EDGES = ("superseded", "resolved-by", "legacy-resolved")


def _strip_alternative_close_edges(root: Path) -> None:
    """Leave the desk as seeded before the alternative-close edges: graph without them."""
    from sldb.api import untrack_document

    from deskops.core import lifecycle
    from deskops.core.paths import package_pythonpath

    for ritual in ("execution", "testing", "closeout"):
        for edge in _ALTERNATIVE_CLOSE_EDGES:
            stem = f"{ritual}-{edge}"
            untrack_document(root / ".sldb", f"RelationDoc/{stem}", pythonpath=package_pythonpath())
            (root / "desk" / "lifecycle" / f"{stem}.md").unlink(missing_ok=True)
    for edge in _ALTERNATIVE_CLOSE_EDGES:
        untrack_document(root / ".sldb", f"RelationTypeDoc/type-{edge}", pythonpath=package_pythonpath())
        (root / "desk" / "lifecycle" / f"type-{edge}.md").unlink(missing_ok=True)
    declared = {
        transition.relation_type
        for node in ("ritual-execution", "ritual-testing", "ritual-closeout")
        for transition in lifecycle.transitions_from(root, node, manual=True)
    }
    assert not declared & set(_ALTERNATIVE_CLOSE_EDGES), declared


def _assert_seed_warning(out: str, edge: str) -> None:
    assert "Warning:" in out, out
    assert f"'{edge}'" in out and "not declared" in out, out
    assert "desk update --apply --only lifecycle" in out, out


def test_w5_supersede_sin_arista_declarada_cierra_con_aviso(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    _strip_alternative_close_edges(root)
    task_id = _desk(root)
    _route(root, task_id)
    ref = _git(root, "rev-parse", "HEAD")

    code, out = _run(
        [
            "closeout",
            "supersede",
            "--task",
            task_id,
            "--reason",
            "el tema ya no existe",
            "--ref",
            ref,
            "--root",
            str(root),
        ]
    )

    assert code == 0, out
    _assert_seed_warning(out, "superseded")
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert _git(root, "log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)") == "superseded"


def test_w5_resolved_by_sin_arista_declarada_cierra_con_aviso(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    _strip_alternative_close_edges(root)
    task_id = _desk(root)
    _route(root, task_id)
    ref = _git(root, "rev-parse", "HEAD")

    code, out = _run(
        [
            "closeout",
            "resolved-by",
            "--task",
            task_id,
            "--reason",
            "entró por PR",
            "--ref",
            ref,
            "--test",
            "tests/test_feature.py",
            "--root",
            str(root),
        ]
    )

    assert code == 0, out
    _assert_seed_warning(out, "resolved-by")
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert _git(root, "log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)") == "resolved-by"


def test_w5_retire_sin_arista_declarada_cierra_con_aviso(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    _strip_alternative_close_edges(root)
    task_id = _desk(root)
    _route(root, task_id)
    _legacy_task(root, task_id)
    ref = _git(root, "rev-parse", "HEAD")

    code, out = _run(
        ["closeout", "retire", "--task", task_id, "--reason", "ya resuelta", "--ref", ref, "--root", str(root)]
    )

    assert code == 0, out
    _assert_seed_warning(out, "legacy-resolved")
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert _git(root, "log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)") == "legacy-resolved"


def test_w5_sembrar_solo_el_ciclo_de_vida_restaura_las_aristas_y_el_aviso_cesa(lifecycle_desk: Path) -> None:
    """The command the warning names seeds only the lifecycle graph (no full desk update)."""
    from deskops.core import lifecycle

    root = lifecycle_desk
    _strip_alternative_close_edges(root)

    code, out = _run(["desk", "update", "--apply", "--only", "lifecycle", "--root", str(root)])

    assert code == 0, out
    declared = {
        transition.relation_type for transition in lifecycle.transitions_from(root, "ritual-execution", manual=True)
    }
    assert declared & set(_ALTERNATIVE_CLOSE_EDGES) == set(_ALTERNATIVE_CLOSE_EDGES), declared
    # Idempotent: a second run has nothing to seed.
    code, out = _run(["desk", "update", "--apply", "--only", "lifecycle", "--root", str(root)])
    assert code == 0 and "up to date" in out, out

    task_id = _desk(root)
    _route(root, task_id)
    ref = _git(root, "rev-parse", "HEAD")
    code, out = _run(
        [
            "closeout",
            "supersede",
            "--task",
            task_id,
            "--reason",
            "el tema ya no existe",
            "--ref",
            ref,
            "--root",
            str(root),
        ]
    )
    assert code == 0, out
    assert "Warning:" not in out, out
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()


def test_n6_los_prompts_del_tester_y_del_coordinador_piden_task_hands_to_closeout() -> None:
    from deskops.core.prompt_view import delivery_instructions as _base_instructions
    from deskops.runtime.scion import render_coordinator_agents_md, render_tester_agents_md

    assert "task_hands_to_closeout" in _base_instructions("tester", "task-x")
    assert "task_hands_to_closeout" in render_tester_agents_md("role-tester", "claude", None, None)
    assert "task_hands_to_closeout" in render_coordinator_agents_md("role-supervisor", "claude", None, None)
