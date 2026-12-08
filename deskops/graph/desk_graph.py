"""The desk's graph: sldb's project graph, as the desk's ``store.yaml`` declares it.

What a desk is made of (where its documents live, which files are nodes, which fields,
sections and lines declare references) is data: ``project_graph`` in
``deskops/data/desk_declaration.yaml``, which ``deskops init`` and ``deskops desk update
--apply`` write to each desk's ``store.yaml`` (``deskops.workspace.declare_desk_graph``). sldb reads it and keeps the graph between commands until a file it read moves
(``sldb.api.project_graph``).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from sldb.api.edges.project_graph import DocumentNode
from sldb.api.edges.project_graph import FileNode
from sldb.api.edges.project_graph import ProjectGraph
from sldb.api.edges.project_graph import ProjectGraphConfig
from sldb.api.edges.project_graph import ProjectGraphExtraction


@lru_cache(maxsize=1)
def declared_desk_graph() -> dict[str, Any]:
    """The ``project_graph`` mapping the package declares for every desk."""
    import yaml

    from deskops.workspace import DESK_DECLARATION_PATH

    return yaml.safe_load(DESK_DECLARATION_PATH.read_text(encoding="utf-8"))["project_graph"]


@lru_cache(maxsize=1)
def desk_graph_config() -> ProjectGraphConfig:
    """The package's desk graph configuration."""
    return ProjectGraphConfig.from_mapping(declared_desk_graph())


def desk_graph(root: Path) -> ProjectGraph:
    """The desk's declared-edge graph: the one its ``store.yaml`` declares, else the package's.

    Either way sldb keeps it between reads until a file it read moves; reading never writes
    (``deskops init`` and ``deskops desk update --apply`` declare it, ``declare_desk_graph``).
    """
    from sldb.api import project_graph
    from sldb.api.edges.project_graph.project_graph_memo import memoized_project_graph
    from sldb.core.exceptions import SLDBStoreError
    from sldb.store.layout import store_exists

    root = Path(root).resolve()
    store = root / ".sldb"
    if not store_exists(store):
        return ProjectGraph(root, desk_graph_config())
    try:
        return project_graph(store)
    except (SLDBStoreError, FileNotFoundError):
        return memoized_project_graph(store, desk_graph_config())


def extract_doc_nodes(root: Path) -> list[DocumentNode]:
    """Every desk document as a node."""
    return desk_graph(root).nodes.documents


def extract_source_file_nodes(root: Path) -> list[FileNode]:
    """Every source, test, config and spec file (and declared materialization target) as a node."""
    return desk_graph(root).nodes.files


def extract_declared_edges(root: Path) -> ProjectGraphExtraction:
    """Every declared edge of the desk and every declared target that does not resolve."""
    return desk_graph(root).extraction()
