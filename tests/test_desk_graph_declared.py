"""The desk's graph is declared in its store (``project_graph`` in ``store.yaml``) and read by sldb.

``deskops init`` and ``deskops desk update --apply`` write the package's declaration
(``declare_desk_graph``); reading never writes: a store that declares none is read with the
package's. sldb keeps the graph between reads while nothing it read moves.
"""

from __future__ import annotations

from pathlib import Path

from sldb.api import DeclaredStore

from deskops.graph.desk_graph import declared_desk_graph
from deskops.graph.desk_graph import desk_graph
from deskops.workspace import declare_desk_graph


def _declared(root: Path) -> dict | None:
    return DeclaredStore.at(root / ".sldb").load_declaration().project_graph


def _set(root: Path, project_graph: dict | None) -> None:
    store = DeclaredStore.at(root / ".sldb")
    store.save_declaration(store.load_declaration().model_copy(update={"project_graph": project_graph}))


def test_an_initialized_desk_declares_the_package_graph(lifecycle_desk: Path) -> None:
    assert _declared(lifecycle_desk) == declared_desk_graph()
    assert declare_desk_graph(lifecycle_desk) is False


def test_a_desk_without_the_graph_is_read_with_the_package_one_and_nothing_is_written(lifecycle_desk: Path) -> None:
    _set(lifecycle_desk, None)

    first = desk_graph(lifecycle_desk)

    assert _declared(lifecycle_desk) is None
    assert first.config.document_extractor == declared_desk_graph()["document_extractor"]
    assert desk_graph(lifecycle_desk) is first


def test_the_declared_graph_is_read_and_declare_restores_the_package_one(lifecycle_desk: Path) -> None:
    _set(lifecycle_desk, {**declared_desk_graph(), "document_extractor": "own_v1"})

    assert desk_graph(lifecycle_desk).config.document_extractor == "own_v1"
    assert declare_desk_graph(lifecycle_desk, apply=False) is True
    assert _declared(lifecycle_desk)["document_extractor"] == "own_v1"

    assert declare_desk_graph(lifecycle_desk) is True

    assert _declared(lifecycle_desk) == declared_desk_graph()
    assert desk_graph(lifecycle_desk).config.document_extractor == declared_desk_graph()["document_extractor"]
