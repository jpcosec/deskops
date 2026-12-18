"""Lifecycle coherence: a state no transition or closeout record can produce is refused on write."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from sldb.api import frontmatter_mapping, normalize_address


def _document_name(ref: str) -> str:
    """The document name of an address in either spelling; a bare name is returned as is."""
    try:
        return str(normalize_address(ref).document)
    except ValueError:
        return ref


LIFECYCLE_SEEDS_DIR = Path(__file__).resolve().parents[1] / "data" / "lifecycle"
COMPLETE = "complete"
#: The ritual a new task starts at: the entry node of the lifecycle graph.
ENTRY_NODE = "ritual-execution"
ENTRY_STATUSES: frozenset[str] = frozenset({"draft"})
DRAWER_STATUSES: frozenset[str] = frozenset({"deferred", "candidate"})
LEGACY_RESOLVED_STATUSES: frozenset[str] = frozenset({"resolved", "closed", "done", "complete", "cancelled"})
OUTSIDE_LIFECYCLE_STATUSES: frozenset[str] = ENTRY_STATUSES | DRAWER_STATUSES | LEGACY_RESOLVED_STATUSES
#: ``status`` -> (last ``history`` item, required ``current_node`` or None for any node): closeout states.
CLOSEOUT_STATES: dict[str, tuple[str, str | None]] = {
    "closed": ("task_completes", COMPLETE),
    "superseded": ("superseded", None),
    "resolved": ("resolved-by", None),
}


@dataclass(frozen=True, slots=True)
class LifecycleEdge:
    relation_type: str
    target: str
    status: str
    condition: str = ""
    source: str = ""


@dataclass(frozen=True, slots=True)
class LifecycleTable:
    entry_node: str
    edges: dict[str, LifecycleEdge]


def _frontmatter(text: str) -> dict:
    mapping = frontmatter_mapping(text)
    return copy.deepcopy(mapping) if mapping is not None else {}


@lru_cache(maxsize=1)
def lifecycle_table() -> LifecycleTable:
    """The entry node and the edges of the packaged lifecycle graph, by relation type."""
    edges: dict[str, LifecycleEdge] = {}
    for path in sorted(LIFECYCLE_SEEDS_DIR.glob("*.md")):
        edge = _edge_from_seed(path)
        if edge is not None:
            edges[edge.relation_type] = edge
    return LifecycleTable(ENTRY_NODE, edges)


def _edge_from_seed(path: Path) -> LifecycleEdge | None:
    data = _frontmatter(path.read_text(encoding="utf-8"))
    relation_type = str(data.get("relation_type") or "")
    if not relation_type or "target_id" not in data:
        return None  # a RelationTypeDoc, not an edge
    attributes = data.get("attributes") or {}
    target = COMPLETE if attributes.get("terminal") else _document_name(str(data["target_id"]))
    status = str((attributes.get("sets") or {}).get("status") or "")
    source = _document_name(str(data.get("source_id") or ""))
    return LifecycleEdge(relation_type, target, status, str(data.get("condition") or ""), source)


def lifecycle_errors(status: str, current_node: str, history: list[str]) -> list[str]:
    """Why ``(status, current_node, history)`` is not a state the lifecycle can produce; ``[]`` when it is."""
    table = lifecycle_table()
    if not history:
        return _empty_history_errors(table, status, current_node)
    return _history_errors(table, status, current_node, history)


def _empty_history_errors(table: LifecycleTable, status: str, current_node: str) -> list[str]:
    errors = []
    if current_node not in ("", table.entry_node):
        errors.append(
            f"current_node: '{current_node}' needs a history; with an empty history a task is at "
            f"the entry node '{table.entry_node}'"
        )
    allowed = OUTSIDE_LIFECYCLE_STATUSES if current_node == "" else ENTRY_STATUSES
    where = "and no current_node" if current_node == "" else f"at '{table.entry_node}'"
    if status not in allowed:
        expected = ", ".join(f"'{s}'" for s in sorted(allowed))
        errors.append(
            f"status: '{status}' is not an entry status; a task with an empty history "
            f"{where} has status {expected} (status changes only through transitions and closeout)"
        )
    return errors


def _history_errors(table: LifecycleTable, status: str, current_node: str, history: list[str]) -> list[str]:
    last = str(history[-1])
    closeout = CLOSEOUT_STATES.get(status)
    if closeout is not None and closeout[0] == last and closeout[1] in (None, current_node):
        return []
    # A manual transition records its reason: ``<relation_type>: <reason>``.
    edge = table.edges.get(last.split(": ", 1)[0])
    if edge is None:
        pairs = ", ".join(f"'{h}' for status '{s}'" for s, (h, _) in sorted(CLOSEOUT_STATES.items()))
        return [
            f"history: last item '{last}' is neither a lifecycle transition "
            f"({', '.join(sorted(table.edges))}) nor a closeout record ({pairs})"
        ]
    errors = []
    if current_node != edge.target:
        errors.append(f"current_node: '{current_node}' does not follow history '{last}'; expected '{edge.target}'")
    if status != edge.status:
        errors.append(f"status: '{status}' does not follow history '{last}'; expected '{edge.status}'")
    return errors
