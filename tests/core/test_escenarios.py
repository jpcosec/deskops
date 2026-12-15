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

N3, W4/N10, N1 y N9 (diagnóstico del 25-11), arreglados por la tarea de
compuertas como reglas: N3, la evidencia ``tests`` corre los ``.py`` citados y
un resultado rojo no cuenta; W4/N10, el gate de cierre corre aunque la tarea
no esté en el Board; N1, una tarea sin ``task_type`` tiene su regla de cierre
``rule-closeout-implicit-code`` en ``error`` y no cierra si ``verify`` falla;
N9, las cláusulas ``preflight``/``bundle`` de las reglas de activación exigen
``engine != "human"``. W3 no lleva marca: ya está arreglado y sus escenarios
de arriba pasan.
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
from closeout_desk import git, receipt_desk, run_cli  # noqa: E402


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
    return run_cli(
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
    task_id = receipt_desk(root)
    _route(root, task_id)
    code, out = run_cli(["closeout", "verify", "--task", task_id, "--root", str(root)])
    assert code == 0, out
    before = git(root, "rev-parse", "HEAD")

    code, out = _commit(root, task_id)

    assert code == 1, out
    assert "task_completes" in out and "task_hands_to_closeout" in out
    assert (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert git(root, "rev-parse", "HEAD") == before


def test_w3_una_tarea_en_testing_no_cierra_sin_tomar_task_hands_to_closeout(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root)
    _route(root, task_id)
    accept_receipts(root, task_id)
    code, out = run_cli(["advance", "task", task_id, "--root", str(root)])
    assert code == 0, out
    code, out = run_cli(["closeout", "verify", "--task", task_id, "--root", str(root)])
    assert code == 0, out

    code, out = _commit(root, task_id)

    assert code == 1, out
    assert "task_completes" in out and "task_hands_to_closeout" in out
    assert (root / "desk" / "tasks" / f"{task_id}.md").exists()


def test_w3_tras_tomar_task_hands_to_closeout_la_tarea_si_cierra(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root)
    _route(root, task_id)
    accept_receipts(root, task_id)
    for _ in range(2):  # execution -> testing -> closeout (task_hands_to_closeout)
        code, out = run_cli(["advance", "task", task_id, "--root", str(root)])
        assert code == 0, out
    code, out = run_cli(["closeout", "verify", "--task", task_id, "--root", str(root)])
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
    task_id = receipt_desk(root)
    _route(root, task_id)
    _tamper_edge_condition(root, "execution-superseded", 'status = "never"')
    before = git(root, "rev-parse", "HEAD")

    code, out = run_cli(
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
    assert git(root, "rev-parse", "HEAD") == before


def test_w5_supersede_toma_la_arista_desde_testing_y_advance_no_la_toma(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root)
    _route(root, task_id)
    accept_receipts(root, task_id)

    # La arista superseded es manual: advance toma task_activates, no el cierre.
    code, out = run_cli(["advance", "task", task_id, "--root", str(root)])
    assert code == 0, out
    task_text = (root / "desk" / "tasks" / f"{task_id}.md").read_text(encoding="utf-8")
    assert "current_node: ritual-testing" in task_text and "status: active" in task_text

    code, out = run_cli(
        [
            "closeout",
            "supersede",
            "--task",
            task_id,
            "--reason",
            "el tema ya no existe",
            "--ref",
            git(root, "rev-parse", "HEAD"),
            "--root",
            str(root),
        ]
    )

    assert code == 0, out
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert git(root, "log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)") == "superseded"


def test_w5_resolved_by_no_cierra_si_la_condicion_de_su_arista_no_se_cumple(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root)
    _route(root, task_id)
    _tamper_edge_condition(root, "execution-resolved-by", 'status = "never"')
    before = git(root, "rev-parse", "HEAD")

    code, out = run_cli(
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
    assert git(root, "rev-parse", "HEAD") == before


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
    task_id = receipt_desk(root)
    _route(root, task_id)
    _legacy_task(root, task_id)
    ref = git(root, "rev-parse", "HEAD")

    code, out = run_cli(
        ["closeout", "retire", "--task", task_id, "--reason", "ya resuelta", "--ref", ref, "--root", str(root)]
    )

    assert code == 0, out
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert git(root, "log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)") == "legacy-resolved"


def test_w5_retire_no_cierra_si_la_condicion_de_su_arista_no_se_cumple(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root)
    _route(root, task_id)
    _legacy_task(root, task_id)
    _tamper_edge_condition(root, "execution-legacy-resolved", 'status = "never"')
    before = git(root, "rev-parse", "HEAD")

    code, out = run_cli(
        ["closeout", "retire", "--task", task_id, "--reason", "ya resuelta", "--ref", before, "--root", str(root)]
    )

    assert code == 1, out
    assert "legacy-resolved" in out and 'status = "never"' in out
    assert (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert git(root, "rev-parse", "HEAD") == before


# ------------------------------------------------------- camino de transición
#
# Un desk sembrado antes de las aristas de cierre alternativo no las declara en
# su grafo. Sin el camino de transición esos cierres eran refusados ("does not
# leave ... run 'desk update --apply'") y el cierre quedaba roto en todo desk
# existente; con él, cierran como antes del cambio y avisan cómo sembrarlas.

_ALTERNATIVE_CLOSE_EDGES = ("superseded", "resolved-by", "legacy-resolved")


def _strip_alternative_close_edges(root: Path) -> None:
    """Leave the desk as seeded before the alternative-close edges: graph without them.

    The linked package store declares those edges too, and a desk reads its lifecycle from
    the link as well, so the link goes first: otherwise the test passed only where the
    package store happened not to be linked (a checkout with no built ``.sldb``).
    """
    from sldb.api import store_links, unlink_store, untrack_document

    from deskops.core import lifecycle
    from deskops.core.paths import package_pythonpath

    for link in store_links(root / ".sldb"):
        unlink_store(root / ".sldb", link["name"])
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
    task_id = receipt_desk(root)
    _route(root, task_id)
    ref = git(root, "rev-parse", "HEAD")

    code, out = run_cli(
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
    assert git(root, "log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)") == "superseded"


def test_w5_resolved_by_sin_arista_declarada_cierra_con_aviso(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    _strip_alternative_close_edges(root)
    task_id = receipt_desk(root)
    _route(root, task_id)
    ref = git(root, "rev-parse", "HEAD")

    code, out = run_cli(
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
    assert git(root, "log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)") == "resolved-by"


def test_w5_retire_sin_arista_declarada_cierra_con_aviso(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    _strip_alternative_close_edges(root)
    task_id = receipt_desk(root)
    _route(root, task_id)
    _legacy_task(root, task_id)
    ref = git(root, "rev-parse", "HEAD")

    code, out = run_cli(
        ["closeout", "retire", "--task", task_id, "--reason", "ya resuelta", "--ref", ref, "--root", str(root)]
    )

    assert code == 0, out
    _assert_seed_warning(out, "legacy-resolved")
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert git(root, "log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)") == "legacy-resolved"


def test_w5_sembrar_solo_el_ciclo_de_vida_restaura_las_aristas_y_el_aviso_cesa(lifecycle_desk: Path) -> None:
    """The command the warning names seeds only the lifecycle graph (no full desk update)."""
    from deskops.core import lifecycle

    root = lifecycle_desk
    _strip_alternative_close_edges(root)

    code, out = run_cli(["desk", "update", "--apply", "--only", "lifecycle", "--root", str(root)])

    assert code == 0, out
    declared = {
        transition.relation_type for transition in lifecycle.transitions_from(root, "ritual-execution", manual=True)
    }
    assert declared & set(_ALTERNATIVE_CLOSE_EDGES) == set(_ALTERNATIVE_CLOSE_EDGES), declared
    # Idempotent: a second run has nothing to seed.
    code, out = run_cli(["desk", "update", "--apply", "--only", "lifecycle", "--root", str(root)])
    assert code == 0 and "up to date" in out, out

    task_id = receipt_desk(root)
    _route(root, task_id)
    ref = git(root, "rev-parse", "HEAD")
    code, out = run_cli(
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


# ------------------------------------------- N3, W4/N10, N1, N9
#
# Cada escenario afirma que el workflow bloquea: el mensaje de la aserción que
# falla es la salida de un cierre/activación que no debió pasar.


def _write_closeout_task(root: Path, task_id: str, *, task_type: str | None, routed: bool) -> None:
    """A tracked task already at ``ritual-closeout`` with no evidence references.

    Mirrors ``_write_declared_task`` in tests/test_closeout_declared_evidence.py:
    the coherent state after taking ``task_hands_to_closeout``, committed and
    tracked (under ``TaskDoc`` when it has no ``task_type``).
    """
    from closeout_desk import track_task

    lines = [
        "---",
        f"id: {task_id}",
        "status: ready_for_closeout",
        "current_node: ritual-closeout",
        'history: ["task_hands_to_testing", "task_hands_to_closeout"]',
        "references: []",
        "depends_on: []",
        "pills: []",
        "files: []",
        "tags: []",
    ]
    if task_type is not None:
        lines.append(f"task_type: {task_type}")
    lines.append("---")
    rel = f"desk/tasks/{task_id}.md"
    (root / rel).write_text(
        "\n".join(lines) + "\n\n# Task X\n\n## Rationale\n\nNot provided.\n\n## Goal\n\nClose.\n\n"
        "## Scope\n\nScoped.\n\n## Implementation Path\n\nDo it.\n\n"
        "## Validation\n\n- pytest\n\n## Done When\n\nClosed.\n",
        encoding="utf-8",
    )
    if routed:
        _route(root, task_id)
    track_task(root, task_id)
    paths = [rel, *(["desk/tasks/Board.md"] if routed else [])]
    git(root, "add", "--", *paths)
    git(root, "commit", "-q", "-m", "route task")


def test_n3_el_cierre_con_los_tests_en_rojo_se_rechaza(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root)
    _route(root, task_id)
    accept_receipts(root, task_id)
    for _ in range(2):  # execution -> testing -> closeout (task_hands_to_closeout)
        code, out = run_cli(["advance", "task", task_id, "--root", str(root)])
        assert code == 0, out
    # The cited test file exists but its test fails: the evidence must not
    # count as a passing validation however the fix surfaces it.
    (root / "tests" / "test_feature.py").write_text(
        "def test_feature() -> None:\n    assert False, 'rojo'\n", encoding="utf-8"
    )
    run_cli(["closeout", "verify", "--task", task_id, "--root", str(root)])
    before = git(root, "rev-parse", "HEAD")

    code, out = _commit(root, task_id)

    assert code == 1, out
    assert (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert git(root, "rev-parse", "HEAD") == before


def test_w4_n10_una_tarea_fuera_del_board_no_se_activa_ni_cierra_sin_compuertas(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    # Activation: off the Board and without the accepted receipts its type
    # asks for, advance must not leave ritual-execution.
    task_id = receipt_desk(root)
    code, out = run_cli(["advance", "task", task_id, "--root", str(root)])
    assert code == 1, out
    task_text = (root / "desk" / "tasks" / f"{task_id}.md").read_text(encoding="utf-8")
    assert "current_node: ritual-execution" in task_text

    # Close: off the Board, at the closeout node and with no evidence at all,
    # closeout commit must still run the gate and refuse.
    other_id = "task-fuera-del-board"
    _write_closeout_task(root, other_id, task_type="task.code", routed=False)
    before = git(root, "rev-parse", "HEAD")

    code, out = run_cli(
        [
            "closeout",
            "commit",
            "--task",
            other_id,
            "--no-run",
            "--reason",
            "escenario W4/N10",
            "--paths",
            "desk",
            "--root",
            str(root),
        ]
    )

    assert code == 1, out
    assert (root / "desk" / "tasks" / f"{other_id}.md").exists()
    assert git(root, "rev-parse", "HEAD") == before


def test_n1_una_tarea_sin_task_type_no_cierra_si_verify_falla(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = "task-sin-tipo"
    _write_closeout_task(root, task_id, task_type=None, routed=True)

    code, out = run_cli(["closeout", "verify", "--task", task_id, "--root", str(root)])
    assert code == 1, out  # verify fails: no evidence of gated-as-code kinds
    before = git(root, "rev-parse", "HEAD")

    code, out = run_cli(
        [
            "closeout",
            "commit",
            "--task",
            task_id,
            "--no-run",
            "--reason",
            "escenario N1",
            "--paths",
            "desk",
            "--root",
            str(root),
        ]
    )

    assert code == 1, out
    assert (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert git(root, "rev-parse", "HEAD") == before


def test_n9_un_recibo_engine_human_no_cumple_la_barrera_de_revision(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root)
    _route(root, task_id)
    evidence = root / "runs" / "review" / "notes.md"
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text("contract read\n", encoding="utf-8")
    # Hand-recorded preflight/bundle: engine human, then disposed accepted by
    # the operator themselves. That must not satisfy the cold-review gate of
    # the activation rule.
    for kind in ("preflight", "bundle"):
        code, out = run_cli(
            [
                "review",
                "record",
                task_id,
                "--kind",
                kind,
                "--operator",
                "Ana",
                "--evidence",
                "runs/review/notes.md",
                "--reason",
                "r",
                "--root",
                str(root),
            ]
        )
        assert code == 0, out
        assert "engine: human" in out
        review_id = next(line.split(": ", 1)[1] for line in out.splitlines() if line.startswith("review: "))
        code, out = run_cli(
            ["review", "dispose", review_id, "--verdict", "accepted", "--reason", "ok", "--root", str(root)]
        )
        assert code == 0, out

    code, out = run_cli(["advance", "task", task_id, "--root", str(root)])

    assert code == 1, out
    task_text = (root / "desk" / "tasks" / f"{task_id}.md").read_text(encoding="utf-8")
    assert "current_node: ritual-execution" in task_text


# ------------------------------------------- N7, N11
#
# N7: una dependencia inexistente (que nunca existió) no satisface
# `all(depends_on: status = "closed")` vaciamente; una dependencia cerrada y
# borrada del desk si cuenta como cerrada. N11: una referencia a la propia
# tarea (follow-up autorreferente) no exime a un archivo cambiado del gate
# de vínculos (atom/materialization).


def _create(root: Path, title: str, **extra: object) -> str:
    from deskops.operations import DeskopsOperations

    payload: dict[str, object] = {
        "title": title,
        "goal": "g",
        "scope": "s",
        "implementation_path": "i",
        "done_when": "d",
        "validation": ["pytest"],
        "task_type": "task.aggregate",
        **extra,
    }
    return DeskopsOperations(root).create_task_bundle(payload).task_id


def test_n7_una_dependencia_inexistente_no_satisface_el_gate_de_activacion(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = _create(root, "Aggregate", depends_on=["task-inexistente"])

    code, out = run_cli(["advance", "task", task_id, "--root", str(root)])

    assert code == 1, out
    assert "task-inexistente" in out
    assert 'all(depends_on: status = "closed")' in out
    task_text = (root / "desk" / "tasks" / f"{task_id}.md").read_text(encoding="utf-8")
    assert "current_node: ritual-execution" in task_text


def test_n7_una_dependencia_cerrada_y_borrada_si_satisface_el_gate(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    # La dependencia existió, se commiteó y su cierre la borró del desk (como
    # hace un closeout): el historial git la recuerda y no bloquea.
    from deskops.core import doc_access

    blocker = _create(root, "Blocker")
    blocker_path = root / "desk" / "tasks" / f"{blocker}.md"
    git(root, "add", "--", blocker_path.relative_to(root).as_posix())
    git(root, "commit", "-q", "-m", "blocker")
    doc_access.untrack_doc(root, blocker_path)
    blocker_path.unlink()
    git(root, "add", "-A", "--", ".sldb", "desk")
    git(root, "commit", "-q", "-m", "close blocker")

    task_id = _create(root, "Depende de la cerrada", depends_on=[blocker])
    code, out = run_cli(["advance", "task", task_id, "--root", str(root)])

    assert code == 0, out
    assert "Current node: ritual-testing" in out


def test_n11_una_autorreferencia_no_exime_del_gate_de_vinculos(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root)
    _route(root, task_id)
    changed = root / "docs" / "diagram.md"
    changed.parent.mkdir(parents=True, exist_ok=True)
    changed.write_text("# Diagrama\n", encoding="utf-8")
    import json as _json

    from deskops.core import doc_access as _da

    payload = _da.read_doc(root / "desk" / "tasks" / f"{task_id}.md", _da.TaskDoc)
    references = [*(payload.get("references") or []), f"task:{task_id}"]
    code, out = run_cli(["edit", "task", task_id, "references", _json.dumps(references), "--root", str(root)])
    assert code == 0, out
    code, out = run_cli(["edit", "task", task_id, "files", _json.dumps(["docs/diagram.md"]), "--root", str(root)])
    assert code == 0, out

    code, out = run_cli(["closeout", "verify", "--task", task_id, "--root", str(root)])

    assert code == 1, out
    assert "missing_changed_file_link" in out


def test_n6_los_prompts_del_tester_y_del_coordinador_piden_task_hands_to_closeout() -> None:
    from deskops.core.prompt_view import delivery_instructions as _base_instructions
    from deskops.runtime.scion import render_coordinator_agents_md, render_tester_agents_md

    assert "task_hands_to_closeout" in _base_instructions("tester", "task-x")
    assert "task_hands_to_closeout" in render_tester_agents_md("role-tester", "claude", None, None)
    assert "task_hands_to_closeout" in render_coordinator_agents_md("role-supervisor", "claude", None, None)
