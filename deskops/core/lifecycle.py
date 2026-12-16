"""The task lifecycle as a graph in the desk's sldb store.

States are the desk's tracked rituals (``RitualDoc:ritual-execution`` and its siblings).
Transitions are sldb ``RelationDoc`` edges between those rituals, typed by a
``RelationTypeDoc`` whose name is the verb (``task_hands_to_testing``), with a ``condition``
written as an sldb ``--where`` predicate over the task and the transition's effects in
``attributes``: ``sets`` (the task fields the transition writes, ``status`` today) and
``terminal`` (the task closes), the convention sldb reads (GO09). The alternative closes
(``superseded``, ``resolved-by``, ``legacy-resolved``) are manual terminal edges of the same
kind, declared from every ritual and taken only by their closeout route. The documents are
managed seeds of the package (``deskops/data/desk_declaration.yaml``, templates in
``deskops/data/lifecycle/``): ``deskops init`` and ``deskops desk update --apply`` write
them under ``desk/lifecycle/`` and rewrite a desk's copy that differs. The queries below
also read the edges of a linked store (the ``current_node`` qualified as
``<alias>:RitualDoc:<node>``), so a desk without local copies still advances. The
activation/closeout rules are applied by sldb from that linked store too: a desk that
inherits its models from the package gets no local rule copies (``seed_desk`` skips
those seeds and ``desk update --apply`` retires copies a linked rule replaces), while
a desk with no linked package keeps its seeded copies. A desk's own lifecycle rules
(its ADR rules, a rule for a type of its own) stay local and tracked.

The activation gate of each factory task type is a ``RuleDoc`` (sldb GO06/GO08), also a
managed seed (``deskops/data/rules/``, written to ``desk/lifecycle/rule-activation-<type>.md``):
``on_transition`` over ``ritual-execution``, with subject ``model <= <TypeDoc>`` so a desk's
subtype inherits it without code, requiring the review receipts the type asks for
(``any(^subject: anchor_state = "intact" and verdict = "accepted" and kind = "<kind>")``) and
the task's dependencies closed (``all(depends_on: status = "closed")``). sldb evaluates those
rules when ``edges_holding`` receives the task as ``document``; an ``error`` finding blocks
every edge and ``edges_blocked`` returns them with the findings ``deskops advance``, ``next``
and ``show`` print.

deskops keeps three things: the ritual a task is at, whose own ``RitualDoc`` says what
``deskops next`` prints there, the call to sldb for the edges whose condition holds
(``sldb.api.edges_holding``) and their effects (``sldb.api.apply_effects``), and the
task's ``history``. There is no second text per ritual: no lifecycle spec file.
The lifecycle rituals and their order come from the packaged seeds
(``deskops.core.models.task_lifecycle.lifecycle_table``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml
from sldb.api import bare, doc_node_id, kind, store_exists

from deskops.core.paths import package_pythonpath
from deskops.core.util import frontmatter, markdown_body

if TYPE_CHECKING:
    from deskops.core.effects import DeskSeeder

LIFECYCLE_DIR = Path("desk") / "lifecycle"
COMPLETE = "complete"
RELATION_TYPE_MODEL = "RelationTypeDoc"
RELATION_MODEL = "RelationDoc"
RITUAL_MODEL = "RitualDoc"
RULE_MODEL = "RuleDoc"
RULE_MODEL_REF = "sldb.models.rule_doc:RuleDoc"


class LifecycleGraphMissing(RuntimeError):
    """The desk's store has no lifecycle graph, or it does not cover a task's state."""


class LifecycleSeedOutOfDate(LifecycleGraphMissing):
    """The edge ``deskops advance`` would take does not carry the package's effect (a desk's
    lifecycle seed older than CC31, ``attributes: {}``): applying it would write a state the
    ``TaskDoc`` validator rejects. Raised before any effect is applied; the fix is
    ``deskops desk update --apply``, which restores the managed seed."""


class HookDefinitionError(RuntimeError):
    """A transition's ``attributes.hooks`` entry is malformed; ``deskops advance`` fails with it
    before persisting anything."""


#: Seconds a post-hook may run unless its entry carries its own ``timeout``.
DEFAULT_HOOK_TIMEOUT = 300


@dataclass(frozen=True, slots=True)
class Hook:
    """One post-hook of a transition: a command (argument list, no shell) run after the transition is persisted."""

    name: str
    run: tuple[str, ...]
    timeout: int = DEFAULT_HOOK_TIMEOUT

    def as_dict(self) -> dict[str, Any]:
        return {"name": self.name, "run": list(self.run), "timeout": self.timeout}


def parse_hooks(raw: Any, relation_doc: str) -> tuple[Hook, ...]:
    """The hooks of ``attributes.hooks`` of the edge authored by ``relation_doc``; raises
    ``HookDefinitionError`` naming the RelationDoc when an entry has no ``name``, no ``run``, a
    ``run`` that is not a list of texts, or a ``timeout`` that is not an integer above zero."""
    if raw in (None, ""):
        return ()
    where = f"{LIFECYCLE_DIR.as_posix()}/{relation_doc}.md"

    def bad(why: str) -> HookDefinitionError:
        return HookDefinitionError(f"Malformed attributes.hooks in {where}: {why}.")

    if not isinstance(raw, list):
        raise bad("hooks must be a list")
    hooks: list[Hook] = []
    for index, entry in enumerate(raw, start=1):
        if not isinstance(entry, dict):
            raise bad(f"entry {index} is not a mapping")
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise bad(f"entry {index} has no name")
        run = entry.get("run")
        if not isinstance(run, list) or not run or not all(isinstance(a, str) for a in run):
            raise bad(f"hook '{name}' needs run as a non-empty list of texts")
        timeout = entry.get("timeout", DEFAULT_HOOK_TIMEOUT)
        if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
            raise bad(f"hook '{name}' has a timeout that is not an integer above zero")
        hooks.append(Hook(name=name, run=tuple(run), timeout=timeout))
    return tuple(hooks)


def hooks_from_text(text: str) -> Any:
    """``attributes.hooks`` of a lifecycle seed's frontmatter text; None when it declares none."""
    attributes = frontmatter(text).get("attributes")
    return attributes.get("hooks") if isinstance(attributes, dict) else None


def provenance_from_text(text: str) -> Any:
    """The ``sldb`` write provenance of a document's frontmatter text; None without it."""
    return frontmatter(text).get("sldb")


def with_hooks(text: str, hooks: Any, provenance: Any = None) -> str:
    """The seed ``text`` with ``attributes.hooks`` set to ``hooks`` (the whole list, in order) and,
    when given, the desk copy's ``sldb`` write provenance (sldb adds it to a document it edits, so
    a copy carrying the hooks has it); the text unchanged when the seed has no frontmatter."""
    front = frontmatter(text)
    if not front:
        return text
    attributes = dict(front.get("attributes") or {})
    attributes["hooks"] = hooks
    front["attributes"] = attributes
    if provenance is not None:
        front = {"sldb": provenance, **front}
    body = markdown_body(text)
    # Pendiente: render_payload de sldb aún no conserva procedencia ni claves no declaradas.
    dumped = yaml.safe_dump(front, sort_keys=False, allow_unicode=True)
    return "---\n" + dumped + "---\n" + (f"\n{body}" if body else "")


@dataclass(frozen=True, slots=True)
class Transition:
    """One edge of the lifecycle graph leaving ``source``, with its effects as the edge declares them."""

    relation_type: str
    source: str
    target: str
    condition: str
    sets: dict[str, Any] = field(default_factory=dict)
    terminal: bool = False
    #: The name of the ``RelationDoc`` that authors the edge (its file is ``desk/lifecycle/<name>.md``).
    relation_doc: str = ""
    #: The findings of the task's ``on_transition`` rules (sldb GO08), as ``finding_dict`` gives
    #: them: every finding on a blocked edge, only alerts on a holding one, none without a document.
    findings: tuple[dict[str, Any], ...] = ()
    #: ``attributes.hooks`` as the edge declares them, unvalidated (``parse_hooks`` validates).
    raw_hooks: Any = None
    #: ``attributes.manual``: the edge is never taken by the normal advance, only by ``advance --back``.
    manual: bool = False

    @property
    def hooks(self) -> tuple[Hook, ...]:
        return parse_hooks(self.raw_hooks, self.relation_doc or self.relation_type)

    def hooks_listing(self) -> list[dict[str, Any]]:
        """The declared hooks as plain mappings for display; a malformed entry is shown as far as it reads."""
        raw = self.raw_hooks if isinstance(self.raw_hooks, list) else []
        return [
            {
                "name": str(e.get("name") or ""),
                "run": [str(a) for a in e["run"]] if isinstance(e.get("run"), list) else [],
                "timeout": e.get("timeout", DEFAULT_HOOK_TIMEOUT),
            }
            for e in raw
            if isinstance(e, dict)
        ]

    @property
    def effects(self) -> dict[str, Any]:
        return {"sets": dict(self.sets), "terminal": self.terminal}


@dataclass(slots=True)
class ReadSnapshot:
    """Reads shared by every task of one read-only pass.

    ``DeskopsOperations.read_snapshot`` opens one; ``transitions_from`` keeps the transitions
    leaving each node in it, ``transition_findings`` the store's rule graph (sldb loads the
    whole index for it, ~3 s on a small desk), the closure service the closeout graph context
    and the operations facade the path, model payload and normalized payload of each task.
    Nothing outlives the pass: the snapshot is dropped when the block closes.
    """

    transitions: dict[str, list[Transition]] = field(default_factory=dict)
    graph_context: Any = None
    rule_graph: Any = None
    has_rules: bool | None = None
    #: Cache key (resolved path or task id) -> (path, model payload, payload with effective fields).
    task_records: dict[str, tuple[Path, dict[str, Any], dict[str, Any]]] = field(default_factory=dict)
    #: Normalized task payloads, keyed by task id, shared by a task's inherited parents.
    task_payloads: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: Resolved task path -> the ``Model:name`` its on_transition rules use.
    task_documents: dict[str, str | None] = field(default_factory=dict)


@dataclass(slots=True)
class TransitionResult:
    current_node: str
    status: str
    progressed: bool
    blocked: bool
    message: str
    #: The transition taken (set when ``progressed``); ``advance_task`` runs its hooks after persisting it.
    transition: Transition | None = None


def entry_node() -> str:
    """The ritual a new task starts at, as the packaged lifecycle table declares it."""
    from deskops.core.models.task_lifecycle import lifecycle_table

    return lifecycle_table().entry_node


def lifecycle_nodes() -> list[str]:
    """The lifecycle rituals in graph order, from the packaged seeds; ``complete`` excluded."""
    from deskops.core.models.task_lifecycle import lifecycle_table

    return list(lifecycle_table().nodes)


def ritual_state(root: Path, current_node: str) -> dict[str, Any]:
    """What ``deskops next`` says at ``current_node``, read from the desk's own ritual.

    The single text per ritual is the ``RitualDoc`` at the node: its ``next_actions`` and
    ``advance_when`` when it declares them, else its ``steps`` and ``completion`` (a desk
    written before those fields existed keeps its rite's text either way). An empty node is
    the entry ritual; ``complete`` has no ritual and no actions."""
    node = current_node or entry_node()
    if node == COMPLETE:
        return {
            "id": COMPLETE,
            "current_node": COMPLETE,
            "phase": COMPLETE,
            "ritual": "",
            "purpose": "No further workflow action is required for this task.",
            "next_actions": ["No active next action for this task."],
            "advance_when": [],
        }
    if node not in lifecycle_nodes():
        raise ValueError(f"No lifecycle ritual matches current node '{current_node}'")
    from deskops.core import doc_access
    from deskops.core.models import RitualDoc

    try:
        path = doc_access.resolve_ritual_selector(root, node)
    except Exception:
        # A desk scaffolded by `add` alone carries the ritual file but does not track it yet;
        # its own text is still on disk at desk/rituals/<suffix>.md.
        path = doc_access.desk_root(root) / "rituals" / f"{node.removeprefix('ritual-')}.md"
        if not path.is_file():
            raise ValueError(f"No ritual file for current node '{current_node}' at {path}") from None
    payload = doc_access.read_doc(path, RitualDoc)
    ritual_path = path.relative_to(root.resolve()).as_posix() if path.is_absolute() else str(path)
    return {
        "id": str(payload.get("id") or node),
        "current_node": node,
        "phase": node.removeprefix("ritual-"),
        "ritual": ritual_path,
        "purpose": str(payload.get("purpose") or ""),
        "next_actions": list(payload.get("next_actions") or []) or list(payload.get("steps") or []),
        "advance_when": list(payload.get("advance_when") or [])
        or ([str(payload["completion"])] if payload.get("completion") else []),
    }


# ---------------------------------------------------------------- conditions
def condition_holds(condition: str, payload: dict[str, Any]) -> bool:
    """Whether an sldb ``--where`` condition (predicates joined by `` and ``) holds on a task payload."""
    from sldb.api import where_matches

    return where_matches(condition, payload)


# ---------------------------------------------------------------- the graph
def _store(root: Path) -> Path:
    return root / ".sldb"


def ritual_export_id(ritual_id: str) -> str:
    return f"{RITUAL_MODEL}:{ritual_id}"


def finding_dict(finding: Any) -> dict[str, Any]:
    """An sldb ``Finding`` (or its dump) as the plain mapping ``show --format json`` prints."""
    if isinstance(finding, dict):  # already dumped (a view row's edge)
        return {key: finding.get(key) for key in ("level", "code", "subject", "what")}
    return {"level": finding.level, "code": finding.code, "subject": finding.subject, "what": finding.what}


def finding_line(finding: dict[str, Any]) -> str:
    """One finding as sldb prints it: ``<level>: [<code>] <node>: <message> | <clause> (seen: ...)``."""
    return f"{finding['level']}: [{finding['code']}] {finding['subject']}: {finding['what']}"


def transition_of(node: str, edge: Any) -> Transition:
    """The edge as a transition; ``effects`` (filled by ``edges_holding``) else the declared attributes."""
    attributes = edge.metadata.get("attributes") or {}
    effects = edge.effects or {"sets": attributes.get("sets") or {}, "terminal": attributes.get("terminal")}
    return Transition(
        relation_type=edge.relation,
        source=node,
        target=bare(edge.target).rsplit(":", 1)[-1],
        condition=str(edge.metadata.get("condition") or ""),
        sets=dict(effects.get("sets") or {}),
        terminal=bool(effects.get("terminal")),
        relation_doc=str(edge.metadata.get("relation_doc") or ""),
        findings=tuple(finding_dict(f) for f in (getattr(edge, "findings", None) or ())),
        raw_hooks=attributes.get("hooks"),
        manual=bool(attributes.get("manual")),
    )


def is_lifecycle_edge(edge: Any) -> bool:
    """An authored edge (a RelationDoc) whose target is a ritual (`st/RitualDoc/<id>`, qualified
    `<alias>:st/RitualDoc/<id>` when it lives in a linked store)."""
    if edge.metadata.get("origin") != "relation_doc" or kind(edge.target) != "document":
        return False
    return bare(edge.target).rsplit(":", 2)[-2:-1] == [RITUAL_MODEL]


def _lifecycle_edges(node: str, edges: list[Any], *, manual: bool = False) -> list[Transition]:
    """The authored edges between rituals, in the order sldb returns them: the manual ones
    (``attributes.manual``) when ``manual``, else the ones the normal advance may take."""
    found = [transition_of(node, e) for e in edges if is_lifecycle_edge(e)]
    return [t for t in found if t.manual is manual]


def _source_ids(root: Path, node: str) -> list[str]:
    """Where the edges leaving ``node`` may live: the local ritual first, then the same ritual
    qualified by each directly linked store that has it (``<alias>:RitualDoc:<node>``). A desk
    that carries its own copies wins over the linked package graph for the same relation type."""
    local = ritual_export_id(node)
    if not store_exists(_store(root)):
        return [local]
    from sldb.api import load_edge_index, store_links

    try:
        index = load_edge_index(_store(root))
        linked = [
            f"{link['name']}:{local}"
            for link in store_links(_store(root))
            if index.node(doc_node_id(f"{link['name']}:{local}")) is not None
        ]
    except Exception:  # noqa: BLE001 - a broken linked index must not hide the local graph
        return [local]
    return [local, *linked]


def _dedupe(transitions: list[Transition]) -> list[Transition]:
    """The transitions by relation type, keeping the first (the local copy wins over the linked
    one; a linked edge under a legacy renamed relation type is the same edge as the local one
    under its current name, ``LEGACY_RELATION_NAMES``)."""
    from deskops.core.models.task_lifecycle import LEGACY_RELATION_NAMES

    seen: set[str] = set()
    kept: list[Transition] = []
    for transition in transitions:
        canonical = LEGACY_RELATION_NAMES.get(transition.relation_type, transition.relation_type)
        if canonical not in seen:
            seen.add(canonical)
            kept.append(transition)
    return kept


def transitions_from(
    root: Path, node: str, *, snapshot: ReadSnapshot | None = None, manual: bool = False
) -> list[Transition]:
    """The lifecycle transitions leaving ``node``, as the desk's graph declares them.

    Topology, conditions and effects all come from the graph: the desk's own store first and,
    for a desk without local copies of an edge, the linked store that owns the ritual under
    its qualified id (``_source_ids``); sldb keeps the composed index while its shards do not move.

    With a ``snapshot``, the transitions leaving a node are read once and reused. Manual
    transitions (``attributes.manual``) are left out unless ``manual``.
    """
    if manual:
        from sldb.api import edges_from as manual_edges_from

        return _dedupe(
            [
                transition
                for source in _source_ids(root, node)
                for transition in _lifecycle_edges(node, manual_edges_from(_store(root), source), manual=True)
            ]
        )
    if snapshot is not None:
        if node not in snapshot.transitions:
            snapshot.transitions[node] = transitions_from(root, node)
        return snapshot.transitions[node]
    from sldb.api import edges_from

    return _dedupe(
        [
            transition
            for source in _source_ids(root, node)
            for transition in _lifecycle_edges(node, edges_from(_store(root), source))
        ]
    )


def transitions_holding(
    root: Path, node: str, payload: dict[str, Any], document: str | None = None
) -> list[Transition]:
    """The transitions leaving ``node`` whose condition holds on ``payload`` (``sldb.api.edges_holding``),
    each with its effects resolved for that payload. With ``document`` (the task's ``Model:name``
    in the store) the task's ``on_transition`` rules run too: an error finding holds every edge back."""
    from sldb.api import edges_holding

    return _dedupe(
        [
            transition
            for source in _source_ids(root, node)
            for transition in _lifecycle_edges(node, edges_holding(_store(root), source, payload, document=document))
        ]
    )


def transitions_blocked(root: Path, node: str, payload: dict[str, Any], document: str) -> list[Transition]:
    """The transitions leaving ``node`` whose condition holds on ``payload`` but that an error
    finding of the task's ``on_transition`` rules blocks (``sldb.api.edges_blocked``), each
    carrying every finding."""
    from sldb.api import edges_blocked

    return _dedupe(
        [
            transition
            for source in _source_ids(root, node)
            for transition in _lifecycle_edges(node, edges_blocked(_store(root), source, payload, document=document))
        ]
    )


def transition_findings(
    root: Path, document: str, payload: dict[str, Any], *, snapshot: ReadSnapshot | None = None
) -> list[dict[str, Any]]:
    """The findings of the task's ``on_transition`` rules read as ``payload`` (``sldb.api.transition_findings``).

    With a ``snapshot``, the store's rule graph is loaded once and shared by every task read of
    the pass (what ``sldb.api.transition_findings`` does on each call); a store without
    ``RuleDoc`` has no findings and loads nothing."""
    if snapshot is None:
        from sldb.api import transition_findings as sldb_transition_findings

        return [finding_dict(f) for f in sldb_transition_findings(_store(root), document, payload)]
    from sldb.api import has_rules, payload_findings, resolve_subject, rule_graph

    if snapshot.has_rules is None:
        snapshot.has_rules = has_rules(_store(root))
    if not snapshot.has_rules:
        return []
    if snapshot.rule_graph is None:
        # The same graph sldb's transition_findings builds: its own index unless the rules
        # may read a linked store (``rule_graph(store, None)``).
        snapshot.rule_graph = rule_graph(_store(root), None)
    graph = snapshot.rule_graph
    return [
        finding_dict(f) for f in payload_findings(graph, "on_transition", resolve_subject(graph, document), payload)
    ]


def task_document(root: Path, task_path: Path) -> str | None:
    """The ``Model:name`` the desk's store tracks ``task_path`` under (the subject of its rules);
    None for an untracked task or a desk without a store, where no rule runs.

    Reads the store indexes deskops already keeps for the pass (``doc_access.index_entries``)
    instead of opening the store once more for every task.
    """
    from deskops.core import doc_access

    if not store_exists(_store(root)):
        return None
    try:
        entry = doc_access.index_entry(root, task_path)
    except Exception:
        return None
    if entry is None or not entry.model or not entry.name:
        return None
    return f"{entry.model}:{entry.name}"


def lifecycle_transitions(root: Path) -> list[Transition]:
    """Every transition of the desk's lifecycle graph, ritual by ritual; empty without a store."""
    if not store_exists(_store(root)):
        return []
    return [t for node in lifecycle_nodes() for t in transitions_from(root, node)]


def take(
    root: Path,
    document: str | None,
    node: str,
    status: str,
    *,
    back_reason: str | None = None,
    relation: str | None = None,
    dry_run: bool = False,
) -> TransitionResult:
    """Take the first transition out of the task's node whose condition holds, with sldb's
    ``take_transition``: it runs the task's ``on_transition`` rules, applies the edge's ``sets``,
    moves ``current_node`` (``complete`` after a ``terminal`` edge), appends the relation type to
    ``history`` and writes the task in one save. ``TaskDoc.__state_machine__`` declares the
    machine, so no other write may move the task.

    ``document`` is the task's ``Model:name`` in the store (``task_document``). With
    ``back_reason`` the task takes the manual transition leaving its node (the return from
    testing to execution); the history entry is ``<relation_type>: <reason>``. With
    ``relation`` the task takes that named edge instead (a manual closing edge such as
    ``superseded`` belongs to ``closeout``, never to plain ``advance``). With ``dry_run``
    nothing is written: ``advance_task`` reads first whether the edge would close the task.
    """
    if node == COMPLETE:
        return TransitionResult(COMPLETE, status, False, False, "Task already complete.")
    if not store_exists(_store(root)):
        raise LifecycleGraphMissing(
            f"No sldb store at {_store(root)}: run 'deskops init' (or 'deskops desk update --apply' on an "
            "existing store) to create the lifecycle graph that 'deskops advance' reads."
        )
    if document is None:
        raise LifecycleGraphMissing(f"The task is not tracked in {_store(root)}: run '{UPDATE_SEEDS}' to track it.")
    selected = _select_transition(root, node, status, back_reason, relation)
    if isinstance(selected, TransitionResult):
        return selected
    relation_name, pool = selected
    transitions = transitions_from(root, node)
    if relation_name is None and not transitions:
        raise LifecycleGraphMissing(
            f"No lifecycle transition leaves '{node}' in the graph of {_store(root)}. "
            "Run 'deskops desk update --apply' to write the lifecycle graph."
        )
    taken = _apply_transition(root, document, relation_name, back_reason, pool or transitions, dry_run)
    if isinstance(taken, TransitionResult):
        return taken
    if not taken.taken:
        return _held_back(node, status, pool if relation is not None else transitions, taken.findings)
    declared = {t.relation_type: t.relation_doc for t in (pool or transitions)}
    transition = _taken_transition(node, taken, declared.get(str(taken.relation), ""))
    _ = transition.hooks  # a malformed hook entry fails here, on the dry run before the write
    status = str(transition.sets.get("status") or status)
    return _taken_result(status, transition, back_reason is not None)


def _taken_result(status: str, transition: Transition, going_back: bool) -> TransitionResult:
    if going_back:
        message = f"Returned to {transition.target} via {transition.relation_type}."
    else:
        verb = "Completed" if transition.terminal else "Advanced to"
        message = f"{verb} {transition.target} via {transition.relation_type}."
    return TransitionResult(transition.target, status, True, False, message, transition)


def _select_transition(root, node, status, back_reason, relation):
    """(relation_name, pool) for a back/named take, or the early TransitionResult when there is none."""
    if back_reason is not None:
        manual = transitions_from(root, node, manual=True)
        # The return edge is the non-terminal manual one; the alternative closes are manual
        # terminal edges of the same node and must never be taken by going back, so a node
        # with only closing edges has no way back.
        back = next((t for t in manual if not t.terminal), None)
        if back is None:
            return TransitionResult(node, status, False, True, f"no hay transicion de vuelta desde {node}")
        return back.relation_type, manual
    if relation is not None:
        normal = transitions_from(root, node)
        named = transitions_from(root, node, manual=True)
        pool = [*normal, *(t for t in named if t.relation_type not in {n.relation_type for n in normal})]
        if relation not in {t.relation_type for t in pool}:
            return TransitionResult(node, status, False, True, f"no transition '{relation}' leaves {node}")
        return relation, pool
    return None, []


def _apply_transition(root, document, relation_name, back_reason, candidates, dry_run):
    """``take_transition`` result, or the held-back result; on failure, checks each candidate edge."""
    from sldb.api import take_transition

    try:
        # ``Model/name``: sldb reads ``A:b`` as a document of the linked store ``A``.
        return take_transition(
            _store(root),
            document.replace(":", "/", 1),
            relation_name,
            back_reason,
            package_pythonpath(),
            dry_run=dry_run,
        )
    except Exception:
        # The new state did not validate: name the desk edge that differs from the package's (b6).
        for candidate in candidates:
            _check_against_package(
                {"id": document.rsplit(":", 1)[-1]}, candidate, COMPLETE if candidate.terminal else candidate.target
            )
        raise


def _held_back(
    node: str, status: str, transitions: list[Transition], findings: list[dict[str, Any]]
) -> TransitionResult:
    """Why no transition was taken: the error findings of the task's rules, else the conditions."""
    errors = [finding_dict(f) for f in findings if f.get("level") == "error"]
    if errors:
        lines = "; ".join(finding_line(f) for f in errors)
        return TransitionResult(node, status, False, True, f"Gate {node} is blocked by its rules: {lines}")
    gates = "; ".join(f"{t.relation_type}: {t.condition}" for t in transitions)
    return TransitionResult(node, status, False, True, f"Gate {node} is not complete ({gates}).")


def _taken_transition(node: str, taken: Any, relation_doc: str) -> Transition:
    """The edge ``take_transition`` took, as a deskops ``Transition`` (its hooks, its effects)."""
    attributes = taken.attributes or {}
    return Transition(
        relation_type=str(taken.relation),
        source=node,
        target=str(taken.target),
        condition="",
        sets=dict(attributes.get("sets") or {}),
        terminal=bool(attributes.get("terminal")),
        relation_doc=relation_doc,
        findings=tuple(finding_dict(f) for f in taken.findings),
        raw_hooks=attributes.get("hooks"),
        manual=bool(attributes.get("manual")),
    )


UPDATE_SEEDS = "deskops desk update --apply"


def _check_against_package(payload: dict[str, Any], transition: Transition, target: str) -> None:
    """Refuse an edge whose effect differs from the package's lifecycle table (b6).

    The ``TaskDoc`` validator checks the new state against ``lifecycle_table()``, the package's
    edges; the desk's edge is what ``advance`` applies. When the two differ (a desk seed older
    than CC31 has no ``attributes.sets``), the write would fail inside pydantic without naming
    the edge, so the edge is compared first: same ``relation_type``, same target, same
    ``sets.status``. The table is cached; no file is read here.
    """
    from deskops.core.models.task_lifecycle import lifecycle_table

    task_id = str(payload.get("id") or "")
    edge_file = f"{LIFECYCLE_DIR.as_posix()}/{transition.relation_doc or transition.relation_type}.md"
    head = f"Cannot advance {task_id} via {transition.relation_type}: the edge {edge_file}"
    tail = f" The desk's lifecycle seeds are out of date: run '{UPDATE_SEEDS}'."
    expected = lifecycle_table().edges.get(transition.relation_type)
    if expected is None:
        raise LifecycleSeedOutOfDate(f"{head} is not a transition of the deskops package lifecycle.{tail}")
    seen = transition.sets.get("status")
    if str(seen or "") != expected.status:
        shown = "missing" if seen in (None, "") else str(seen)
        raise LifecycleSeedOutOfDate(
            f"{head} does not set status {expected.status} (attributes.sets.status is {shown}).{tail}"
        )
    if target != expected.target:
        raise LifecycleSeedOutOfDate(f"{head} does not lead to {expected.target} (it leads to {target}).{tail}")


# ---------------------------------------------------------------- writing the graph
def seed_changes(root: Path, result: Any) -> list[str]:
    """What a desk scaffold did to the lifecycle graph: ``wrote <path>`` and ``rewrote <path>`` lines."""
    root = root.resolve()
    prefix = LIFECYCLE_DIR.as_posix() + "/"
    created = [path.resolve().relative_to(root).as_posix() for path in result.created_paths]
    rewritten = [path.resolve().relative_to(root).as_posix() for path in result.rewritten_paths]
    return [f"wrote {rel}" for rel in created if rel.startswith(prefix)] + [f"rewrote {rel}" for rel in rewritten]


def _stale_renamed_lifecycle_edges(root: Path) -> list[tuple[str, str, str]]:
    """``(path, old relation name, current name)`` of the desk's lifecycle documents whose relation
    type the package renamed (``LEGACY_RELATION_NAMES``: the same registry the history migration
    rewrites). A desk's own edge -- a relation type the package never declared, renamed or not --
    is not in the registry and is never listed. Edges come before their ``type-`` documents, so a
    retirement never removes a type still in use by a surviving stale edge."""
    from deskops.core.models.task_lifecycle import LEGACY_RELATION_NAMES, LIFECYCLE_SEEDS_DIR, lifecycle_table

    declared: set[str] = set(lifecycle_table().edges)
    for seed in LIFECYCLE_SEEDS_DIR.glob("*.md"):
        name = str(frontmatter(seed.read_text(encoding="utf-8")).get("name") or "")
        if name:
            declared.add(name)
    directory = Path(root).resolve() / LIFECYCLE_DIR
    stale: list[tuple[str, str, str]] = []
    if directory.is_dir():
        for path in sorted(directory.glob("*.md")):
            seed_frontmatter = frontmatter(path.read_text(encoding="utf-8"))
            relation = str(seed_frontmatter.get("relation_type") or seed_frontmatter.get("name") or "")
            current = LEGACY_RELATION_NAMES.get(relation)
            if current and current in declared:
                stale.append((f"{LIFECYCLE_DIR.as_posix()}/{path.name}", relation, current))
    return sorted(stale, key=lambda item: (Path(item[0]).name.startswith("type-"), item[0]))


def stale_renamed_lifecycle_edges(root: Path) -> list[str]:
    """The desk-relative paths `desk update --apply` retires: lifecycle edges the package renamed."""
    return [relative for relative, _old, _new in _stale_renamed_lifecycle_edges(root)]


def retire_stale_renamed_lifecycle_edges(root: Path) -> list[str]:
    """Retire every renamed lifecycle edge the desk still carries; return what was retired.

    The equivalent of `deskops retire` for a managed seed, without its ``--reason``/``--ref``
    ceremony (the package's rename is both): the file and its store record go in one transaction
    and the removal is recorded in ``desk/retirements.jsonl``, so the retired path is never
    seeded again. Without this the new edge is seeded next to the old one and `advance` keeps
    taking the old edge, whose history the ``TaskDoc`` validator rejects, and fails asking for
    another `desk update --apply`."""
    from deskops.core import doc_access
    from deskops.core.retire import record_retirement

    root = Path(root).resolve()
    lines: list[str] = []
    with doc_access.desk_transaction(root) as transaction:
        for relative, old, current in _stale_renamed_lifecycle_edges(root):
            stem = Path(relative).stem
            renamed_stem = stem[: -len(old)] + current if stem.endswith(old) else current
            replacement = f"{LIFECYCLE_DIR.as_posix()}/{renamed_stem}.md"
            refs = [replacement] if (root / replacement).is_file() else [current]
            record_retirement(
                root,
                relative,
                f"the deskops package renamed this lifecycle edge to {current}; "
                "desk update retires the old edge so advance does not take it",
                refs,
                transaction=transaction,
            )
            doc_access.delete_doc(root, root / relative)
            lines.append(f"retired {relative} (renamed to {current})")
    return lines


def linked_rule_names(root: Path) -> set[str]:
    """Names of the lifecycle rules sldb applies from the store's linked package store
    (``sldb``'s linked rules: the rules of each directly linked store the desk inherits a
    model from). Empty when there is no such store or its index cannot be read: a broken
    linked index must not stop a desk from keeping (or seeding) its local copies."""
    if not store_exists(_store(root)):
        return set()
    try:
        from sldb.api import linked_rules

        return {
            str(rule["name"])
            for rule in linked_rules(_store(root))
            if str(rule["name"]).startswith(("rule-activation-", "rule-closeout-"))
        }
    except Exception:  # noqa: BLE001 - fall back to the desk's local rule copies
        return set()


def local_lifecycle_rules_to_retire(root: Path) -> list[str]:
    """The desk-relative paths `desk update --apply` retires: local copies of lifecycle
    rules the linked store applies to this desk (empty without a linked store)."""
    root = Path(root).resolve()
    names = linked_rule_names(root)
    directory = root / LIFECYCLE_DIR
    if not names or not directory.is_dir():
        return []
    return [
        f"{LIFECYCLE_DIR.as_posix()}/{path.name}" for path in sorted(directory.glob("rule-*.md")) if path.stem in names
    ]


def retire_local_lifecycle_rules(root: Path) -> list[str]:
    """Retire every local copy of an activation/closeout rule that the linked package
    store now applies for this desk; return what was retired.

    Like ``retire_stale_renamed_lifecycle_edges``: file and store record go in one
    transaction and the removal is recorded in ``desk/retirements.jsonl``, so the path
    is never seeded again. A rule the linked store does not carry (the desk's own, for
    its own types) is never listed, and without a linked store nothing is retired."""
    from deskops.core import doc_access
    from deskops.core.retire import record_retirement

    root = Path(root).resolve()
    targets = [root / relative for relative in local_lifecycle_rules_to_retire(root)]
    if not targets:
        return []
    lines: list[str] = []
    with doc_access.desk_transaction(root) as transaction:
        for path in targets:
            relative = f"{LIFECYCLE_DIR.as_posix()}/{path.name}"
            record_retirement(
                root,
                relative,
                f"the linked package store applies the lifecycle rule {path.stem}; desk update retires the local copy",
                [f"RuleDoc:{path.stem}"],
                transaction=transaction,
            )
            doc_access.delete_doc(root, path)
            lines.append(f"retired {relative} (applied from the linked store)")
    return lines


def _ritual_paths() -> dict[str, str]:
    return {f"desk/rituals/{node.removeprefix('ritual-')}.md": node for node in lifecycle_nodes()}


def tracked_line(model: str, path: str) -> str | None:
    """The change line for a lifecycle document the declared includes tracked; None for any other."""
    if path.startswith(LIFECYCLE_DIR.as_posix() + "/"):
        return f"tracked {path}"
    ritual = _ritual_paths().get(path)
    if model == RITUAL_MODEL and ritual:
        return f"tracked {path} as {ritual_export_id(ritual)}"
    return None


def ensure_rule_model(root: Path) -> bool:
    """Register sldb's ``RuleDoc`` in the desk's store when it lacks it (``sldb.api.add_model``);
    True when it was registered now. Tracking an activation rule needs the model, and each
    ``model <= <TypeDoc>`` of a rule's subject needs the type registered, which the deskops
    models always are."""
    from sldb.api import add_model, is_model_registered

    if is_model_registered(_store(root), RULE_MODEL):
        return False
    add_model(_store(root), RULE_MODEL_REF, pythonpath=package_pythonpath())
    return True


def write_lifecycle_graph(root: Path, seeder: DeskSeeder | None = None) -> list[str]:
    """Make the desk's store carry the lifecycle graph; return what was written or tracked.

    Idempotent: writes the managed lifecycle seeds (the graph; the activation/closeout rules
    only when no linked store applies them) and
    restores one the desk changed (``workspace.seed_desk``), retires the renamed edges the desk
    still carries (``retire_stale_renamed_lifecycle_edges``) and the local copies of lifecycle
    rules a linked store applies (``retire_local_lifecycle_rules``), registers sldb's relation models
    and ``RuleDoc`` when the store lacks them and tracks the declared desk documents
    (``workspace.apply_desk_includes``): the lifecycle documents and the lifecycle rituals by
    their ids. Any other declared document pending is tracked too and reported in the same way.
    """
    from sldb.api import init_relations, is_model_registered

    root = root.resolve()
    changes = seed_changes(root, seeder.seed_desk(root, restore_managed=True)) if seeder is not None else []
    changes.extend(retire_stale_renamed_lifecycle_edges(root))
    changes.extend(retire_local_lifecycle_rules(root))
    if not all(is_model_registered(_store(root), name) for name in (RELATION_MODEL, RELATION_TYPE_MODEL)):
        init_relations(_store(root), pythonpath=package_pythonpath())
    ensure_rule_model(root)
    pending = {path: model for model, path in seeder.pending_desk_includes(root)} if seeder is not None else {}
    for path in seeder.apply_desk_includes(root) if seeder is not None else []:
        model = pending.get(path, "")
        changes.append(tracked_line(model, path) or f"tracked {path} as {model}")
    return changes
