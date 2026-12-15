from __future__ import annotations

import json
from pathlib import Path

import pytest
from sldb.api import GraphSnapshot, load_derived, update_store_indexes

from deskops.ops.graph.export import (
    SNAPSHOT_DERIVED_NAME,
    build_graph_snapshot,
    load_saved_graph_snapshot,
    networkx_path_for_snapshot,
    write_graph_snapshot,
)
from deskops.ops.graph.view import GraphReadError as GraphSnapshotReadError
from deskops.ops.graph.view import project_graph_view
from deskops.ops.graph.view import read_graph_file as read_graph_snapshot


def test_build_graph_snapshot_combines_nodes_and_declared_edges(tmp_path: Path) -> None:
    write_atom(tmp_path / "desk/atoms/atom-existing.md", "atom-existing", "Existing Atom")
    write(tmp_path / "deskops/operations.py", "def run() -> None:\n    pass\n")
    write(
        tmp_path / "desk/tasks/008-write-kgdb-graph-snapshot.md",
        """# Write KGDB graph snapshot

ID: task-008-write-kgdb-graph-snapshot

## Related Atoms

- atom-existing

## Notes

Explicit source file reference: `deskops/operations.py`.
""",
    )

    snapshot = build_graph_snapshot(tmp_path)
    validated = GraphSnapshot.model_validate(snapshot)
    nodes_by_id = {node.identity.node_id: node for node in validated.nodes}

    assert snapshot["metadata"]["schema"] == "deskops_kgdb_graph_snapshot_v1"
    assert snapshot["metadata"]["runtime_output_path"] == "sldb-derived:deskops.graph.snapshot"
    assert snapshot["metadata"]["node_count"] >= 3
    assert snapshot["metadata"]["edge_count"] >= 2

    task_node = nodes_by_id["task:task-008-write-kgdb-graph-snapshot"]
    assert task_node.identity.node_type == "task"
    assert [(edge.target_id, edge.relation_type) for edge in task_node.edges] == [
        ("atom:atom-existing", "references"),
        ("source_file:deskops/operations.py", "references"),
    ]
    assert task_node.edges[0].metadata == {
        "role": "references",
        "source_kind": "declared",
        "confidence": "high",
        "provenance_path": "desk/tasks/008-write-kgdb-graph-snapshot.md",
        "provenance_locator": "line:7:related atoms",
        "extractor": "desk_declared_edges_v1",
    }


def test_write_graph_snapshot_saves_derived_in_store_not_a_loose_file(tmp_path: Path) -> None:
    write_atom(tmp_path / "desk/atoms/atom-existing.md", "atom-existing", "Existing Atom")

    assert write_graph_snapshot(tmp_path) is None

    assert not (tmp_path / ".sldb_cache").exists()
    saved = load_derived(tmp_path, SNAPSHOT_DERIVED_NAME)
    assert saved is not None
    GraphSnapshot.model_validate(saved)


def test_write_graph_snapshot_with_output_writes_that_export_file(tmp_path: Path) -> None:
    write_atom(tmp_path / "desk/atoms/atom-existing.md", "atom-existing", "Existing Atom")
    destination = tmp_path / "exported" / "deskops.kg.json"

    assert write_graph_snapshot(tmp_path, destination) == destination

    payload = json.loads(destination.read_text(encoding="utf-8"))
    GraphSnapshot.model_validate(payload)
    assert payload["metadata"]["runtime_output_path"] == destination.as_posix()
    assert load_derived(tmp_path, SNAPSHOT_DERIVED_NAME) is None


def test_saved_snapshot_is_invalidated_by_index_generation_and_rebuilt(tmp_path: Path) -> None:
    """A second build after writing a document must not read the old snapshot back: writing a
    document and recommitting the store indexes moves the generation, ``load_derived`` then
    yields None, and loading the saved snapshot rebuilds it at the new generation."""
    write_atom(tmp_path / "desk/atoms/atom-existing.md", "atom-existing", "Existing Atom")
    write_graph_snapshot(tmp_path)
    first = load_saved_graph_snapshot(tmp_path)
    assert first["metadata"]["node_count"] == 1

    write_atom(tmp_path / "desk/atoms/atom-new.md", "atom-new", "New Atom")
    update_store_indexes(tmp_path)

    assert load_derived(tmp_path, SNAPSHOT_DERIVED_NAME) is None
    rebuilt = load_saved_graph_snapshot(tmp_path)
    assert rebuilt["metadata"]["node_count"] == 2
    assert load_saved_graph_snapshot(tmp_path)["metadata"]["node_count"] == 2
    assert not (tmp_path / ".sldb_cache").exists()


def test_snapshot_path_helpers_keep_projections_separate(tmp_path: Path) -> None:
    preferred = tmp_path / "graphs" / "deskops.kg.json"

    assert networkx_path_for_snapshot(preferred) == (tmp_path / "graphs" / "deskops.nx.json")


def test_the_project_graph_view_is_what_the_built_snapshot_reads_back(tmp_path: Path) -> None:
    """The graph commands read sldb's project graph directly; it is the graph `graph build` writes."""
    write_atom(tmp_path / "desk/atoms/atom-existing.md", "atom-existing", "Existing Atom")
    write(
        tmp_path / "desk/tasks/task-source.md",
        "# Source task\n\n## Related Atoms\n\n- atom-existing\n- atom-missing\n",
    )
    write(tmp_path / "deskops/tool.py", "VALUE = 1\n")

    live = project_graph_view(tmp_path)
    write_graph_snapshot(tmp_path)
    built_path = tmp_path / "built.kg.json"
    built_path.write_text(json.dumps(load_saved_graph_snapshot(tmp_path)), encoding="utf-8")
    built = read_graph_snapshot(built_path)

    def nodes(view):
        return [(node.id, node.kind, node.path, node.label) for node in view.nodes]

    assert nodes(live) == nodes(built)
    assert live.edges == built.edges
    assert ("task:desk/tasks/task-source.md", "atom:atom-existing", "references") in {
        (e.source, e.target, e.role) for e in live.edges
    }


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def write_atom(path: Path, atom_id: str, title: str) -> None:
    write(
        path,
        f"""---
id: {atom_id}
title: {title}
five_wh_one_plus: what
tags: []
---

# {title}

## Answer

Existing knowledge.
""",
    )


def test_read_graph_snapshot_flattens_nested_edges() -> None:
    path = Path(__file__).resolve().parents[1] / "fixtures/golden/graph_snapshot.kg.json"

    snapshot = read_graph_snapshot(path)

    atom = next(node for node in snapshot.nodes if node.id == "atom:atom-golden-one")
    assert atom.kind == "atom"
    assert atom.path == "desk/atoms/atom-golden-one.md"
    assert isinstance(atom.identity, dict)
    assert atom.identity["node_id"] == "atom:atom-golden-one"
    assert atom.label == "Golden atom one"

    edge = next(edge for edge in snapshot.edges if edge.source == "task:task-golden-alpha")
    assert edge.target == "atom:atom-golden-one"
    assert edge.role == "references"
    assert edge.provenance_path == "desk/tasks/task-golden-alpha.md"
    assert edge.provenance_locator == "line:43:related atoms"
    assert edge.extractor == "desk_declared_edges_v1"


def test_read_graph_snapshot_accepts_top_level_edges_and_id_identity(tmp_path: Path) -> None:
    snapshot = {
        "nodes": [{"identity": {"node_id": "task:source", "node_type": "task"}, "semantics": {"title": "Source"}}],
        "edges": [{"source": "task:source", "target": "atom:missing", "role": "references"}],
    }
    path = _write(tmp_path, json.dumps(snapshot))

    result = read_graph_snapshot(path)

    assert [(node.id, node.kind, node.label) for node in result.nodes] == [("task:source", "task", "Source")]
    assert [(edge.source, edge.target, edge.role) for edge in result.edges] == [
        ("task:source", "atom:missing", "references")
    ]


def test_read_graph_snapshot_rejects_missing_file(tmp_path: Path) -> None:
    path = tmp_path / "missing.json"

    with pytest.raises(GraphSnapshotReadError, match="graph snapshot not found"):
        read_graph_snapshot(path)


def test_read_graph_snapshot_rejects_invalid_json(tmp_path: Path) -> None:
    path = _write(tmp_path, "{not json")

    with pytest.raises(GraphSnapshotReadError, match="not valid JSON"):
        read_graph_snapshot(path)


def test_read_graph_snapshot_rejects_missing_key(tmp_path: Path) -> None:
    path = _write(tmp_path, json.dumps({"version": "1.0"}))

    with pytest.raises(GraphSnapshotReadError, match="missing the nodes list"):
        read_graph_snapshot(path)

    path = _write(tmp_path, json.dumps({"nodes": [{"kind": "atom"}]}))

    with pytest.raises(GraphSnapshotReadError, match="missing its id"):
        read_graph_snapshot(path)


def test_read_graph_snapshot_rejects_malformed_shape(tmp_path: Path) -> None:
    path = _write(tmp_path, json.dumps({"nodes": {}}))

    with pytest.raises(GraphSnapshotReadError, match="missing the nodes list"):
        read_graph_snapshot(path)

    path = _write(tmp_path, json.dumps({"nodes": ["node"]}))

    with pytest.raises(GraphSnapshotReadError, match="non-object node"):
        read_graph_snapshot(path)

    path = _write(tmp_path, json.dumps({"nodes": [{"id": "task:source", "edges": {}}]}))

    with pytest.raises(GraphSnapshotReadError, match="node edges must be a list"):
        read_graph_snapshot(path)


def _write(path: Path, content: str) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    target = path / "snapshot.json"
    target.write_text(content, encoding="utf-8")
    return target
