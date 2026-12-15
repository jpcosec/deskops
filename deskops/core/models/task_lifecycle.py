"""The lifecycle coherence of a task: the table the ``TaskDoc`` validator checks against.

A task's ``status``, ``current_node`` and ``history`` are effects of the lifecycle graph
(``deskops advance``) and of closeout (``deskops closeout``). A write that does not go through
them (``sldb fields update``, ``sldb docs update``, ``sldb serve`` ``/save``) still builds the
document's model, so the model refuses a payload no transition could have produced (CC37).

The table comes from the package, not from a desk's store: the ``RelationDoc`` seeds of
``deskops/data/lifecycle/`` (each edge's ``relation_type``, its source and target ritual and the
``attributes.sets.status`` it writes; a ``terminal`` edge leads to ``complete``) and
``ENTRY_NODE`` (the ritual a new task starts at). A desk's managed copy of
the edges that differs is restored by ``deskops desk update --apply``, so the package is the
source.

A task is coherent in one of three states:

* entry: ``history`` is empty, ``current_node`` is the entry node (or empty, which ``deskops
  advance`` reads as the entry node) and ``status`` is in ``ENTRY_STATUSES``; a task with no
  ``current_node`` is outside the lifecycle and may also hold a drawer status
  (``DRAWER_STATUSES``) or a pre-lifecycle resolved one (``LEGACY_RESOLVED_STATUSES``);
* after a transition: the last ``history`` item is the ``relation_type`` of an edge, and
  ``current_node`` and ``status`` are that edge's target and ``sets.status``;
* closed by closeout: ``(status, last history item)`` is a pair of ``CLOSEOUT_STATES``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from deskops.core.paths import DESK_DATA_PATH
from deskops.core.util import frontmatter

#: Packaged seeds live in ``deskops/data/`` (the package dir), not next to this module
#: (``deskops/core/models/``); resolve them through the package constant in ``core.paths``.
LIFECYCLE_SEEDS_DIR = DESK_DATA_PATH / "lifecycle"
COMPLETE = "complete"

#: The ritual a new task starts at: the entry node of the lifecycle graph. It is the one
#: ritual the packaged edges declare with no non-manual edge leading into it; named here once
#: because the seeds carry no order of their own.
ENTRY_NODE = "ritual-execution"

#: Relation types a desk written before their rename still records in a task's ``history``,
#: mapped to the name that edge carries now. ``deskops desk update --apply`` rewrites them
#: (``legacy_state_migration``); until it runs, the validator refuses the old name.
LEGACY_RELATION_NAMES: dict[str, str] = {"task_activates": "task_hands_to_testing"}

#: The status ``task_hands_to_closeout`` wrote before its rename to ``ready_for_closeout``:
#: a task that reached ``ritual-closeout`` under the old name is migrated to the new status.
LEGACY_STATUS_NAMES: dict[str, str] = {"ready_for_testing": "ready_for_closeout"}

#: The status a task may hold before its first transition: ``draft``, the ``status_default`` of
#: ``TaskDoc`` that ``compile_task_spec`` writes (``deskops add task`` and the drawer promotion
#: take no status). Every task of the six desks in the entry state holds ``draft`` (CC37 b2/c1);
#: a legacy value found in a desk would be added here, one line each.
ENTRY_STATUSES: frozenset[str] = frozenset({"draft"})

#: The statuses a drawer task outside the lifecycle may also hold (no ``current_node``, empty
#: history): ``deferred``, what ``deskops promote inbox-to-drawer-task`` writes
#: (``services/drawer.py``), and ``candidate``, the status of the 67 drawer candidates of the
#: workspace-documental plan in the deskops desk (``desk/drawer/tasks/workspace-documental/``).
#: Adding ``candidate`` is a revisable decision of the plan coordinator (CC37 c4).
DRAWER_STATUSES: frozenset[str] = frozenset({"deferred", "candidate"})

#: The statuses of a task resolved before the lifecycle existed (no ``current_node``, empty
#: history): what ``deskops closeout retire`` removes (``services/closure.py``, ``close_retired``).
#: ``cancelled`` is the legacy status of the pre-CC31 desks (Governance); adding it is a revisable
#: decision of the plan coordinator (task.debug of legacy states, d1).
LEGACY_RESOLVED_STATUSES: frozenset[str] = frozenset({"resolved", "closed", "done", "complete", "cancelled"})

#: Every status a task outside the lifecycle (``current_node`` and ``history`` empty) may hold.
OUTSIDE_LIFECYCLE_STATUSES: frozenset[str] = ENTRY_STATUSES | DRAWER_STATUSES | LEGACY_RESOLVED_STATUSES

#: ``status`` -> (last ``history`` item, required ``current_node`` or None for any node): the
#: states closeout writes, each the record of a declared terminal edge of the packaged graph.
#: ``closed`` is ``task_completes`` (it leads to ``complete``; ``deskops advance`` does not
#: persist it and ``closeout commit`` removes the task, so it appears only in a direct
#: write); ``superseded`` and ``resolved`` are the records of the manual edges ``superseded``
#: and ``resolved-by`` that ``deskops closeout supersede`` and ``closeout resolved-by`` take
#: from whatever node the task was in (``retire`` takes ``legacy-resolved``, which sets no
#: status: the task keeps its own and is removed).
CLOSEOUT_STATES: dict[str, tuple[str, str | None]] = {
    "closed": ("task_completes", COMPLETE),
    "superseded": ("superseded", None),
    "resolved": ("resolved-by", None),
}

#: The statuses that end a task or keep it outside the lifecycle: what closeout writes
#: (``CLOSEOUT_STATES``, ``superseded`` among them), a pre-lifecycle resolved status and a drawer
#: status. Any other status that is not an entry status is non-terminal (``active``,
#: ``ready_for_closeout``, ``blocked``...): with an empty history nothing backs it.
TERMINAL_STATUSES: frozenset[str] = (
    frozenset({"superseded"}) | frozenset(CLOSEOUT_STATES) | LEGACY_RESOLVED_STATUSES | DRAWER_STATUSES
)

#: The status a non-terminal task with an empty history is migrated to (decision of the
#: overlord, 2026-11-11, revisable): no transition and no receipt back its advanced status.
MIGRATED_STATUS = "draft"


@dataclass(frozen=True, slots=True)
class LifecycleEdge:
    relation_type: str
    target: str
    status: str
    #: The seed's ``--where`` condition; one relation declared from several rituals (the
    #: alternative closes) carries the same condition on every edge.
    condition: str = ""
    source: str = ""


@dataclass(frozen=True, slots=True)
class LifecycleTable:
    entry_node: str
    edges: dict[str, LifecycleEdge]
    #: The lifecycle rituals in graph order (entry first, each next reached by an edge from
    #: one already listed); ``complete`` is not a ritual and is not listed.
    nodes: tuple[str, ...] = ()


@lru_cache(maxsize=1)
def lifecycle_table() -> LifecycleTable:
    """The entry node and the edges of the packaged lifecycle graph, by relation type."""
    edges: dict[str, LifecycleEdge] = {}
    for path in sorted(LIFECYCLE_SEEDS_DIR.glob("*.md")):
        edge = _edge_from_seed(path)
        if edge is not None:
            edges[edge.relation_type] = edge
    return LifecycleTable(ENTRY_NODE, edges, tuple(_ordered_nodes(edges)))


def _edge_from_seed(path: Path) -> LifecycleEdge | None:
    data = frontmatter(path.read_text(encoding="utf-8"))
    relation_type = str(data.get("relation_type") or "")
    if not relation_type or "target_id" not in data:
        return None  # a RelationTypeDoc, not an edge
    attributes = data.get("attributes") or {}
    target = COMPLETE if attributes.get("terminal") else str(data["target_id"]).rsplit(":", 1)[-1]
    status = str((attributes.get("sets") or {}).get("status") or "")
    source = str(data.get("source_id") or "").rsplit(":", 1)[-1]
    return LifecycleEdge(
        relation_type, target, status, condition=str(data.get("condition") or ""), source=source
    )


def _ordered_nodes(edges: dict[str, LifecycleEdge]) -> list[str]:
    nodes: list[str] = [ENTRY_NODE]
    seen = {ENTRY_NODE}
    queue = [ENTRY_NODE]
    while queue:
        node = queue.pop(0)
        for edge in edges.values():
            if edge.source == node and edge.target != COMPLETE and edge.target not in seen:
                seen.add(edge.target)
                nodes.append(edge.target)
                queue.append(edge.target)
    return nodes


def _history_base(item: str) -> str:
    """The relation type of a history item, without the reason a manual transition records."""
    return item.split(": ", 1)[0] if ": " in item else item


def _legacy_history_name(history: list[str]) -> tuple[str, str] | None:
    """The first ``(old, new)`` rename a history item still carries; None when it carries none."""
    for item in history:
        base = _history_base(str(item))
        if base in LEGACY_RELATION_NAMES:
            return base, LEGACY_RELATION_NAMES[base]
    return None


def _renamed_history(history: list[str]) -> list[str]:
    """The history with every renamed relation type under its current name (reasons kept)."""
    renamed: list[str] = []
    for item in history:
        text = str(item)
        base = _history_base(text)
        renamed.append(LEGACY_RELATION_NAMES[base] + text[len(base) :] if base in LEGACY_RELATION_NAMES else text)
    return renamed


#: Prefix of the per-task operator ids a pre-CC31 desk recorded in ``history`` in place of a
#: relation type (``operator-task-<slug>-ready-for-testing``): the old model wrote the operator
#: that moved the task, not the edge it travelled.
LEGACY_OPERATOR_PREFIX = "operator-"


def _operator_relation(status: str, current_node: str) -> str | None:
    """The current relation type a legacy operator record stands for, or None when the task's
    (renamed) status and node do not name exactly one edge or closeout record."""
    after_status = LEGACY_STATUS_NAMES.get(status, status)
    candidates = {
        edge.relation_type
        for edge in lifecycle_table().edges.values()
        if edge.target == current_node and edge.status == after_status
    }
    closeout = CLOSEOUT_STATES.get(after_status)
    if closeout is not None and closeout[1] in (None, current_node):
        candidates.add(closeout[0])
    return candidates.pop() if len(candidates) == 1 else None


def _migrated_operator_history(status: str, current_node: str, history: list[str]) -> list[str] | None:
    """``history`` with its last item rewritten when it is a legacy operator record: the current
    relation type the task's status and node name, reason kept. The earlier items are the old
    model's provenance and stay as written; the validator reads only the last."""
    if not history:
        return None
    last = str(history[-1])
    base = _history_base(last)
    if not base.startswith(LEGACY_OPERATOR_PREFIX):
        return None
    relation = _operator_relation(status, current_node)
    if relation is None:
        return None
    return [*history[:-1], relation + last[len(base) :]]


def lifecycle_errors(status: str, current_node: str, history: list[str]) -> list[str]:
    """Why ``(status, current_node, history)`` is not a state the lifecycle can produce; ``[]``
    when it is. Each line names the field and the value expected."""
    table = lifecycle_table()
    if not history:
        return _empty_history_errors(table, status, current_node)
    legacy = _legacy_history_name(history)
    if legacy is not None:
        old, new = legacy
        return [
            f"history: '{old}' is the old name of '{new}'; run 'deskops desk update --apply' "
            "to migrate it to the current lifecycle names"
        ]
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
            f"{where} has status {expected} (status changes only through deskops "
            "advance and deskops closeout)"
        )
    return errors


def _history_errors(table: LifecycleTable, status: str, current_node: str, history: list[str]) -> list[str]:
    last = str(history[-1])
    closeout = CLOSEOUT_STATES.get(status)
    if closeout is not None and closeout[0] == last and closeout[1] in (None, current_node):
        return []
    # A manual transition records its reason: ``<relation_type>: <reason>``.
    edge = table.edges.get(last.split(": ", 1)[0] if ": " in last else last)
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


#: What the owner of a task the migration table does not cover is told to do (b1).
UNMIGRATABLE_SUGGESTION = (
    "decide its state: deskops closeout supersede --task <id> --reason ... --ref ... if it was "
    "replaced, deskops closeout resolved-by --task <id> --reason ... --ref <commit> --test <file> "
    "if its work is done, or recreate it with deskops add task"
)


def legacy_state_migration(status: str, current_node: str, history: list[str]) -> dict[str, tuple[Any, Any]] | None:
    """The fields that bring a pre-CC31 task to a coherent state, as ``{field: (before, after)}``.

    ``{}`` when the state is already coherent; ``None`` when it is incoherent and the table does
    not decide it (the task's owner does). The table applies to an empty history only:

    * ``superseded``: ``history [superseded]``, the closeout record; ``current_node`` stays;
    * a pre-lifecycle resolved status (``LEGACY_RESOLVED_STATUSES``) or a drawer status
      (``DRAWER_STATUSES``) at a node: ``current_node ''``, outside the lifecycle;
    * a non-terminal status that is not an entry status (not in ``TERMINAL_STATUSES`` nor
      ``ENTRY_STATUSES``): ``status draft`` and, when ``current_node`` is set and is not the entry
      node, ``current_node`` the entry node (an empty one stays empty). ``deskops desk update``
      also prepends ``migration_note`` to the task's summary.

    A task whose ``history`` carries a relation type renamed since (``LEGACY_RELATION_NAMES``)
    or whose status is the name ``task_hands_to_closeout`` wrote before its rename
    (``LEGACY_STATUS_NAMES``) is rewritten to the current names, ``current_node`` staying.
    A last history item that is a legacy per-task operator id (``LEGACY_OPERATOR_PREFIX``) is
    rewritten to the one current relation type its (renamed) status and node name; the earlier
    items stay as the old model wrote them.

    The result is checked against ``lifecycle_errors``, so it never proposes an incoherent state.
    """
    if not lifecycle_errors(status, current_node, history):
        return {}
    renamed_changes = _renamed_changes(status, current_node, history)
    if renamed_changes is not None:
        return renamed_changes
    if history:
        return None
    changes: dict[str, tuple[Any, Any]] = {}
    if status == "superseded":
        changes["history"] = ([], ["superseded"])
    elif status in LEGACY_RESOLVED_STATUSES | DRAWER_STATUSES and current_node:
        changes["current_node"] = (current_node, "")
    elif status not in TERMINAL_STATUSES and status not in ENTRY_STATUSES:
        changes["status"] = (status, MIGRATED_STATUS)
        entry_node = lifecycle_table().entry_node
        if current_node and current_node != entry_node:
            changes["current_node"] = (current_node, entry_node)
    else:
        return None
    after_status = changes.get("status", (status, status))[1]
    after_node = changes.get("current_node", (current_node, current_node))[1]
    after_history = changes.get("history", (history, history))[1]
    return None if lifecycle_errors(after_status, after_node, after_history) else changes


def _renamed_changes(status: str, current_node: str, history: list[str]) -> dict[str, tuple[Any, Any]] | None:
    """The rename of relation types, legacy operator records and of the pre-rename closeout
    status, when it lands the task in a coherent state; None when the history carries no old
    name or the result is not."""
    renamed = _renamed_history(history)
    renamed = _migrated_operator_history(status, current_node, renamed) or renamed
    changes: dict[str, tuple[Any, Any]] = {}
    if renamed != history:
        changes["history"] = (list(history), renamed)
    if status in LEGACY_STATUS_NAMES and renamed and _history_base(renamed[-1]) == "task_hands_to_closeout":
        changes["status"] = (status, LEGACY_STATUS_NAMES[status])
    if not changes:
        return None
    after_status = changes.get("status", (status, status))[1]
    after_history = changes.get("history", (history, history))[1]
    return None if lifecycle_errors(after_status, current_node, after_history) else changes


def migration_note(status: str, today: date | None = None) -> str:
    """The line the migration of a non-terminal status prepends to the task's summary."""
    day = (today or datetime.now(UTC).date()).isoformat()
    return f"Migrada a draft por deskops desk update: estado heredado '{status}' sin history ({day})."


def summary_with_migration_note(summary: str, status: str, today: date | None = None) -> str:
    """``'<note> <previous summary>'`` on one line; the note alone when the summary was empty."""
    previous = " ".join(str(summary or "").split())
    note = migration_note(status, today)
    return f"{note} {previous}" if previous else note
