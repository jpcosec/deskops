"""``deskops graph build``: sldb's project graph of the desk as a KGDB GraphSnapshot.

The graph is sldb's (``desk_graph``); this module only lays its nodes and edges out in the
KGDB node-link shape (``sldb.api.GraphSnapshot`` validates it). By default the snapshot is a
derived payload in the store's SQLite index (``sldb.api.save_derived`` under
``deskops.graph.snapshot``), never a loose file; with an explicit ``--output`` it is written
to that path instead, because that file is an export the user asked for. The graph commands
read the project graph live, so a missing or stale derived snapshot is rebuilt, not an error.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from deskops.core.project_graph import desk_graph

SNAPSHOT_SCHEMA = "deskops_kgdb_graph_snapshot_v1"
SNAPSHOT_EXTRACTOR = "deskops_kgdb_snapshot_v1"
SNAPSHOT_DERIVED_NAME = "deskops.graph.snapshot"
NETWORKX_DERIVED_NAME = "deskops.graph.networkx"
SNAPSHOT_DERIVED_REF = f"sldb-derived:{SNAPSHOT_DERIVED_NAME}"


class GraphSnapshotCapabilityError(RuntimeError):
    """Raised when sldb graph snapshot validation support is unavailable."""


def networkx_path_for_snapshot(snapshot_path: Path) -> Path:
    """Return the sibling NetworkX path for a GraphSnapshot destination."""
    without_json = snapshot_path.with_suffix("")
    if without_json.suffix == ".kg":
        return without_json.with_suffix(".nx.json")
    return snapshot_path.with_suffix(".nx.json")


def build_graph_snapshot(root: Path, *, runtime_output_path: str | None = None) -> dict[str, Any]:
    """The desk's project graph as a KGDB GraphSnapshot payload: one node per id, its edges nested."""
    graph = desk_graph(root.resolve())
    nodes: dict[str, dict[str, Any]] = {}
    for node in (*graph.nodes.documents, *graph.nodes.files):
        item = node.to_dict()
        merged = nodes.setdefault(item["id"], {**item, "provenance": []})
        merged["provenance"].append(item["provenance"])
        for key, value in item.items():
            if key != "provenance" and value is not None:
                merged.setdefault(key, value)
    edges = graph.extraction().edges
    by_source: dict[str, list[dict[str, Any]]] = {}
    for edge in edges:
        by_source.setdefault(edge.source_id, []).append(
            {
                "target_id": edge.target_id,
                "relation_type": edge.role,
                "metadata": {
                    "role": edge.role,
                    "source_kind": edge.source_kind,
                    "confidence": edge.confidence,
                    "provenance_path": edge.provenance_path,
                    "provenance_locator": edge.provenance_locator,
                    "extractor": edge.extractor,
                },
            }
        )
    snapshot_nodes = [
        {
            "identity": {"node_id": node_id, "node_type": node["kind"]},
            "edges": by_source.get(node_id, []),
            "semantics": {
                key: value
                for key, value in node.items()
                if key not in {"id", "kind", "provenance"} and value is not None
            },
            "source": {"extractor": SNAPSHOT_EXTRACTOR, "provenance": node["provenance"]},
        }
        for node_id, node in sorted(nodes.items())
    ]
    return {
        "version": "1.0",
        "nodes": snapshot_nodes,
        "metadata": {
            "schema": SNAPSHOT_SCHEMA,
            "extractor": SNAPSHOT_EXTRACTOR,
            "runtime_output_path": runtime_output_path or SNAPSHOT_DERIVED_REF,
            "source_extractors": [
                graph.config.document_extractor,
                graph.config.file_extractor,
                graph.config.edge_extractor,
            ],
            "node_count": len(snapshot_nodes),
            "edge_count": len(edges),
        },
    }


def _validated_snapshot(snapshot: dict[str, Any]) -> Any:
    """The snapshot validated against sldb's GraphSnapshot (capability guard)."""
    try:
        from sldb.api import GraphSnapshot
    except ImportError as exc:
        raise GraphSnapshotCapabilityError(
            "sldb graph API unavailable (sldb.api.GraphSnapshot); upgrade structuredLanguageDB before running "
            "`deskops graph build`."
        ) from exc
    return GraphSnapshot.model_validate(snapshot)


def _save_derived_snapshot(root: Path, snapshot: dict[str, Any]) -> None:
    """Store the snapshot (and its NetworkX projection) as derived payloads sealed with the
    store index generation, so ``load_derived`` yields them only while that generation is current."""
    from sldb.api import save_derived, save_graph_snapshot

    save_derived(root, SNAPSHOT_DERIVED_NAME, snapshot)
    # The NetworkX node-link projection is sldb's format conversion; sldb.api exposes it only
    # as a file write, so convert through a throwaway temp file outside the desk and keep the
    # payload itself as a derived entry, not as a loose file in the desk.
    with tempfile.TemporaryDirectory(prefix="deskops-graph-nx-") as tmp:
        nx_path = Path(tmp) / "deskops.nx.json"
        save_graph_snapshot(_validated_snapshot(snapshot), nx_path)
        networkx_payload = json.loads(nx_path.read_text(encoding="utf-8"))
    save_derived(root, NETWORKX_DERIVED_NAME, networkx_payload)


def load_saved_graph_snapshot(root: Path) -> dict[str, Any]:
    """The saved snapshot payload, rebuilt (and re-saved) when none is current.

    ``load_derived`` returns None when nothing was saved or the index generation moved
    since it was saved; the graph commands never trusted a snapshot file (they read the
    project graph live), so rebuilding here matches what a missing file used to do.
    """
    from sldb.api import load_derived

    payload = load_derived(root, SNAPSHOT_DERIVED_NAME)
    if payload is not None:
        return payload
    snapshot = build_graph_snapshot(root)
    _validated_snapshot(snapshot)
    _save_derived_snapshot(root, snapshot)
    return snapshot


def load_saved_networkx_snapshot(root: Path) -> dict[str, Any]:
    """The saved NetworkX projection payload, rebuilt together with the snapshot when stale."""
    from sldb.api import load_derived

    payload = load_derived(root, NETWORKX_DERIVED_NAME)
    if payload is not None:
        return payload
    load_saved_graph_snapshot(root)
    payload = load_derived(root, NETWORKX_DERIVED_NAME)
    if payload is None:  # pragma: no cover - load_saved_graph_snapshot just saved it at this generation
        raise GraphSnapshotCapabilityError("sldb derived NetworkX snapshot unavailable after rebuild.")
    return payload


def write_graph_snapshot(root: Path, output_path: Path | None = None) -> Path | None:
    """Save the graph snapshot: to ``output_path`` as an explicit export file, else as a
    derived payload in the store index (``None`` return: no desk file was written)."""
    snapshot = build_graph_snapshot(
        root, runtime_output_path=output_path.as_posix() if output_path is not None else None
    )
    _validated_snapshot(snapshot)
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return output_path
    _save_derived_snapshot(root, snapshot)
    return None
