"""El desk lee las aristas del store enlazado y `desk update` deja de sembrarlas.

Un desk enlazado a un store dueño del grafo (sus rituales y aristas trackeados) avanza
una tarea sin copias locales de las aristas: las consultas de ``lifecycle`` resuelven el
``current_node`` calificado (``<alias>:RitualDoc:<node>``) en el store enlazado, igual que
``sldb.api.take_transition``.
"""

from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from activation_receipts import accept_receipts  # noqa: E402

from deskops.core import doc_access, lifecycle  # noqa: E402
from deskops.core.models.task import TaskDoc  # noqa: E402
from deskops.core.paths import package_pythonpath  # noqa: E402
from deskops.operations import DeskopsOperations  # noqa: E402


def _build_desk(root: Path) -> None:
    """A desk as `deskops init` leaves it: store, scaffold and lifecycle graph."""
    from deskops.ops.bootstrap import SLDBBootstrap
    from deskops.ops.desk_seed import seed_desk

    root.mkdir(parents=True)
    with contextlib.redirect_stdout(io.StringIO()):
        assert SLDBBootstrap().init_local_store(root) == 0
    seed_desk(root)
    lifecycle.write_lifecycle_graph(root, seeder=DeskopsOperations(root))


def _drop_local_edges(root: Path) -> None:
    """Remove every local edge copy (and untrack the rituals, whose files stay): the desk
    keeps only its rule copies, so the graph can only come from the linked store."""
    from sldb.api import delete_document, untrack_document

    lifecycle_dir = root / "desk" / "lifecycle"
    with contextlib.redirect_stdout(io.StringIO()):
        for path in sorted(lifecycle_dir.glob("*.md")):
            if not path.name.startswith("rule-"):
                delete_document(root / ".sldb", f"desk/lifecycle/{path.name}", pythonpath=package_pythonpath())
        for name in ("phase", "execution", "testing", "closeout"):
            untrack_document(root / ".sldb", f"desk/rituals/{name}.md", pythonpath=package_pythonpath())


@pytest.fixture
def linked_desk(tmp_path: Path) -> tuple[Path, str]:
    """A desk linked to an owner store that owns the graph, with no local edge copies
    and a task.code whose activation receipts are accepted (built in setup, like the
    session template in tests/conftest.py)."""
    owner = tmp_path / "owner"
    # Build the owner without linking the package store of this checkout: a transitive
    # link under the same alias would merge a second, older graph into the qualified ids.
    from deskops.ops.bootstrap import SLDBBootstrap

    original = SLDBBootstrap._deskops_owner_store
    SLDBBootstrap._deskops_owner_store = lambda self: None  # type: ignore[method-assign]
    try:
        _build_desk(owner)
    finally:
        SLDBBootstrap._deskops_owner_store = original  # type: ignore[method-assign]

    root = tmp_path / "repo"
    _build_desk(root)
    bundle = DeskopsOperations(root).create_task_bundle(
        {
            "title": "Tarea enlazada",
            "goal": "goal de ejemplo",
            "scope": "alcance de ejemplo",
            "validation": ["pytest"],
            "task_type": "task.code",
        }
    )

    from sldb.api import link_store

    with contextlib.redirect_stdout(io.StringIO()):
        link_store(root / ".sldb", owner / ".sldb", "deskops", replace=True)
    _drop_local_edges(root)
    accept_receipts(root, bundle.task_id)
    return root, bundle.task_id


def test_un_desk_sin_copias_locales_de_las_aristas_avanza(linked_desk: tuple[Path, str]) -> None:
    root, task_id = linked_desk
    assert not [p for p in (root / "desk" / "lifecycle").glob("*.md") if not p.name.startswith("rule-")]

    transitions = lifecycle.transitions_from(root, "ritual-execution")
    assert [t.relation_type for t in transitions] == ["task_hands_to_testing"]

    _, result = DeskopsOperations(root).advance_task(task_id)
    assert result is not None and result.progressed, result.message if result else None
    payload = doc_access.read_doc(root / "desk" / "tasks" / f"{task_id}.md", TaskDoc)
    assert payload.get("current_node") == "ritual-testing"
