"""`deskops view`: the read-only views the deskops UI draws (contract: docs/deskops-ui.md).

`board` and `task` are sldb ViewDocs (`deskops/data/views/`) evaluated by
`sldb.api.run_view`; `project` turns that result into the contract. What the ViewDoc model
cannot express yet is added by the CLI from deskops' existing read operations, each named by
its pending sldb hypothesis (CC34 H1-H8):

- H1-H3 `gates`: `DeskopsOperations.show_task` (the transitions leaving the node, whether
  their condition holds, and the task's `on_transition` findings);
- H4 `closeout`: on the board, the task's `evidence` receipts (the ViewDoc's `evidence`
  section) per declared fact; in the task view, `verify_task_closeout` without writing receipts;
- H5 the lifecycle nodes' `phase`/`purpose` and `next`: the lifecycle spec and
  `next_action_report`;
- H6 the effective (inherited) pills, atoms, tags, validation, done_when and references:
  `doc_access.resolve_task_payload` (the board instead reads `tags__effective` from its
  ViewDoc row, as it does for pills/atoms/references, without reading any task in Python);
- the board's `phases`: `phases` is a list of nested models, which the index projection
  behind a view row does not carry (scalars and lists of scalars only), so the projection reads
  them from the Board document and joins each phase task to its row of the tasks section;
- `receipts` (task view only): the task's ReviewDocs read from the store's composed edge
  index (`sldb.api.load_edge_index`), where sldb derives each receipt's
  `subject__anchor_state`, the `anchor_state` the activation rules read on `^subject`.

`drawer` and `inbox` are listed by their ViewDocs (the package includes track both folders,
the drawer under `drawer-<stem>`, H10) and each file is read for its markdown, excerpt and
revision; `agents` is what is not a document (`deskops.surfaces.view.desk_agents`).
graph_ui reads `GET /views/<view>` from `sldb serve` and calls `project` in process.
"""

from __future__ import annotations

import hashlib
import re
import shlex
from pathlib import Path
from typing import Any

from deskops.surfaces.cli.render import render, render_error

CONTRACT_VERSION = 1
BOARD_REF = Path("desk") / "tasks" / "Board.md"
EXCERPT_LINES = 3
SLDB_VIEWS = ("board", "task")
_TEMPLATE_HINT = re.compile(r"^_.*_$")
_NOTE_STAMP = re.compile(r"^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})-")


class ViewError(RuntimeError):
    """The view cannot be produced at all (no desk, unknown task)."""


# ---------------------------------------------------------------- sldb
def run_view(root: Path, name: str, params: dict[str, str] | None = None) -> dict[str, Any]:
    """`sldb.api.run_view` of the ViewDoc `name` on the desk's store."""
    from sldb.api import run_view as sldb_run_view

    return sldb_run_view(Path(root) / ".sldb", name, params or {})


def _require_board(root: Path) -> Path:
    board = root / BOARD_REF
    if not board.is_file():
        raise ViewError(f"No desk board at {board}; run 'deskops init' first.")
    return board


def task_params(root: Path, selector: str) -> dict[str, str]:
    """The `task` ViewDoc's params for a task selector (id, unique prefix or file name)."""
    from deskops.operations import doc_access

    root = Path(root).resolve()
    _require_board(root)
    try:
        path = doc_access.resolve_artifact_selector(root, "artifact.task", root / "desk" / "tasks", selector)
    except (FileNotFoundError, ValueError) as exc:
        raise ViewError(f"Task '{selector}' does not resolve: {exc}") from exc
    return {"id": str(doc_access.resolve_task_payload(root, path.stem, path=path).get("id") or path.stem)}


def board_view(root: Path) -> dict[str, Any]:
    root = Path(root).resolve()
    _require_board(root)
    from deskops.operations import doc_access

    with doc_access.desk_read_session(root):
        return project("board", run_view(root, "board"), root)


def task_view(root: Path, selector: str) -> dict[str, Any]:
    root = Path(root).resolve()
    from deskops.operations import doc_access

    with doc_access.desk_read_session(root):
        return project("task", run_view(root, "task", task_params(root, selector)), root)


# ---------------------------------------------------------------- projection
def project(view: str, result: dict[str, Any], root: Path) -> dict[str, Any]:
    """The contract payload of `view` (`board` or `task`) from its `run_view` result, plus the
    CLI aggregates H1-H6 read from the desk at `root`."""
    if view not in SLDB_VIEWS:
        raise ViewError(f"Unknown view: {view}")
    from deskops.operations import DeskopsOperations

    root = Path(root).resolve()
    projection = _Projection(root, result, DeskopsOperations(root))
    with projection.ops.read_snapshot():
        return projection.board() if view == "board" else projection.task()


def _rows(result: dict[str, Any], key: str) -> list[dict[str, Any]]:
    section = (result.get("sections") or {}).get(key) or {}
    if "groups" in section:
        return [row for group in section["groups"] for row in group["rows"]]
    return list(section.get("rows") or [])


def _error(errors: list[dict[str, str]], reference: str, cause: str, task: str | None = None) -> None:
    item = {"reference": reference, "cause": cause}
    if task:
        item["task"] = task
    if item not in errors:
        errors.append(item)


class _Projection:
    def __init__(self, root: Path, result: dict[str, Any], ops: Any) -> None:
        self.root = root
        self.result = result
        self.ops = ops
        boards = _rows(result, "board")
        if not boards:
            raise ViewError(f"No desk board at {root / BOARD_REF}; run 'deskops init' first.")
        self.board_row = boards[0]
        from deskops.operations import doc_access

        self.computed_task_refs = doc_access.board_task_refs(self.root, self.root / BOARD_REF)
        self.pill_rows = _rows(result, "pills")
        self.atom_rows = _rows(result, "atoms")
        self.evidence_rows: dict[str, list[dict[str, Any]]] = {}
        for row in _rows(result, "evidence"):
            subject = str(row["fields"].get("subject") or "").split("@", 1)[0].removeprefix("doc:")
            self.evidence_rows.setdefault(subject, []).append(row["fields"])

    # ------------------------------------------------ lookups over the rows
    @staticmethod
    def _find(rows: list[dict[str, Any]], ref: str) -> dict[str, Any] | None:
        for row in rows:
            if ref in (row["name"], row["path"], str(row["fields"].get("id") or "")):
                return row
        return None

    def _board_pills(self) -> list[str]:
        return [str(p) for p in self.board_row["fields"].get("pills") or []]

    def _board_task_rows(self, errors: list[dict[str, str]]) -> list[dict[str, Any]]:
        """The rows of the routed tasks, computed from the store's task files (the store is the truth).

        The order is `board_task_refs`': the legacy Board order of the survivors first, then the
        rest by path. A task file the store does not track is an error, as a Board reference to a
        missing file was before."""
        tasks_dir = (self.root / "desk" / "tasks").resolve()
        by_path = {(self.root / row["path"]).resolve(): row for row in _rows(self.result, "tasks")}
        chosen: list[dict[str, Any]] = []
        for ref in self.computed_task_refs:
            path = (self.root / str(ref)).resolve()
            if not path.is_relative_to(tasks_dir) or path.suffix != ".md" or path.name == "Board.md":
                _error(errors, str(ref), "Board reference is outside desk/tasks/ or is not a task file.")
                continue
            row = by_path.get(path)
            if row is None:
                _error(errors, str(ref), "Board reference points to a missing task file.")
                continue
            if any(row is seen for seen in chosen):
                _error(errors, str(ref), "Task listed twice in the Board.")
                continue
            chosen.append(row)
        return chosen

    def _pills(
        self, refs: list[tuple[str, str]], errors: list[dict[str, str]], *, detail: bool, task: str | None = None
    ) -> list[dict[str, Any]]:
        pills = []
        for pill_id, source in refs:
            row = self._find(self.pill_rows, pill_id)
            if row is None:
                _error(
                    errors,
                    pill_id,
                    f"Pill referenced by the {source} does not resolve to a PillDoc.",
                    task if source == "task" else None,
                )
                continue
            doc = row["fields"]
            item = {"id": pill_id, "title": str(doc.get("title") or ""), "source": source}
            if detail:
                item.update({key: str(doc.get(key) or "") for key in ("what", "when", "how_not")})
            pills.append(item)
        return pills

    def _atoms(
        self, ids: list[str], errors: list[dict[str, str]], *, detail: bool, task: str | None = None
    ) -> list[dict[str, Any]]:
        atoms = []
        for atom_id in ids:
            row = self._find(self.atom_rows, atom_id)
            if row is None:
                _error(errors, atom_id, "Atom referenced by the task does not resolve to an AtomDoc.", task)
                continue
            doc = row["fields"]
            item = {"id": atom_id, "title": str(doc.get("title") or "")}
            if detail:
                item["question"] = str(doc.get("five_wh_one_plus") or "")
                item["answer"] = str(doc.get("answer") or "")
            atoms.append(item)
        return atoms

    # ------------------------------------------------ CLI aggregates (H1-H6)
    def _effective(self, stem: str, path: str | None = None) -> dict[str, Any]:
        """H6: the task's payload with its inherited fields (`resolve_task_payload`).

        The view row already names the file, so the record is read once per task and shared
        with its gates and closeout reads inside the same read snapshot.
        """
        return self.ops.task_record(stem, path=(self.root / path) if path else None)[2]

    @staticmethod
    def _atom_ids(payload: dict[str, Any]) -> list[str]:
        ids = [str(item) for item in payload.get("effective_atoms") or payload.get("atoms") or []]
        ids += [
            str(ref)
            for ref in payload.get("effective_references") or payload.get("references") or []
            if str(ref).startswith("atom-")
        ]
        return list(dict.fromkeys(ids))

    def _gates(self, stem: str, task_id: str, node: str, errors: list[dict[str, str]]) -> list[dict[str, Any]]:
        """H1-H3: `show_task`'s gates; no gate out of a non-final node is an error with its cause."""
        from deskops.operations import lifecycle

        task, gates = self.ops.show_task(stem)
        if task is not None and not gates and node and node != lifecycle.COMPLETE:
            try:
                lifecycle.transitions_from(self.root, node, snapshot=self.ops.snapshot)
                cause = f"The desk lifecycle graph declares no transition leaving {node}."
            except Exception as exc:
                cause = f"Lifecycle gates unavailable: {exc}"
            _error(errors, task_id, cause)
        return [dict(gate) for gate in gates]

    def _closeout(
        self, stem: str, node: str, errors: list[dict[str, str]], path: str | None = None
    ) -> dict[str, Any] | None:
        """H4: `verify_task_closeout` (read only), one evidence entry per gate."""
        try:
            report = self.ops.verify_task_closeout(stem, task_path=(self.root / path) if path else None)
        except Exception as exc:
            _error(errors, stem, f"verify_task_closeout failed: {exc}")
            return None
        at_closeout = node == "ritual-closeout"
        evidence = []
        for name, gate in report.get("gates", {}).items():
            state = "holds" if gate.get("ok") else ("failing" if at_closeout else "pending")
            evidence.append(
                {
                    "gate": name,
                    "state": state,
                    "evidence": list(gate.get("evidence") or []),
                    "findings": list(gate.get("findings") or []),
                }
            )
        for finding in report.get("findings", []):
            if finding.get("code") == "unknown_closeout_evidence":
                evidence.append({"gate": "unknown", "state": "failing", "evidence": [], "findings": [finding]})
        return {
            "ok": bool(report.get("ok")),
            "declared": list(report.get("declared") or []),
            "found": list(report.get("found") or []),
            "summary": report.get("summary"),
            "implicit_code": bool(report.get("implicit_code")),
            "alerts": list(report.get("alerts") or []),
            "evidence": evidence,
        }

    def _held_receipts(self, export_id: str) -> dict[str, str]:
        """Accepted, intact evidence receipts by declared fact, for this task's export id."""
        return {
            str(item.get("fact") or ""): str(item.get("id") or "")
            for item in self.evidence_rows.get(export_id, [])
            if item.get("verdict") == "accepted" and item.get("subject__anchor_state") == "intact"
        }

    @staticmethod
    def _group_closeout_facts(declared: list[str]) -> dict[str, list[str]]:
        """Declared facts grouped by gate, in closeout-verify order (atom/materialization join)."""
        order = ("tests", "atom", "materialization", "commit", "document", "external")
        gates: dict[str, list[str]] = {}
        for fact in sorted(declared, key=lambda f: order.index(f) if f in order else len(order)):
            gate = "atom_or_materialization_link" if fact in ("atom", "materialization") else fact
            gates.setdefault(gate, []).append(fact)
        return gates

    @staticmethod
    def _receipt_gate_evidence(
        gates: dict[str, list[str]], held: dict[str, str], type_facts: list[str], *, at_closeout: bool
    ) -> tuple[list[dict[str, Any]], list[str], bool]:
        """Per-gate evidence entries, held fact names, and whether every type fact is held."""
        evidence, found, ok = [], [], True
        for gate, facts in gates.items():
            receipts = [held[fact] for fact in facts if fact in held]
            if receipts:
                found.append("|".join(fact for fact in facts if fact in held))
            elif any(fact in type_facts for fact in facts):
                ok = False
            evidence.append(
                {
                    "gate": gate,
                    "state": "holds" if receipts else ("failing" if at_closeout else "pending"),
                    "evidence": receipts,
                    "findings": [],
                }
            )
        return evidence, found, ok

    def _closeout_receipts(self, export_id: str, payload: dict[str, Any], node: str) -> dict[str, Any]:
        """The board card's closeout: per declared fact, whether an accepted, intact ``evidence``
        receipt records it, the facts the closeout rule (``rule-closeout-*``) reads. ``atom`` and
        materialization are one gate, either holds it. Nothing is verified here: the task
        view shows ``closeout verify``'s preview of the facts the task's references produce."""
        type_facts, extra_facts, _unknown, implicit = self.ops.closure.declared_closeout_facts(payload)
        from deskops.operations import order_evidence_kinds

        declared = order_evidence_kinds([*type_facts, *extra_facts])
        # The gates in the order `closeout verify` reports them, so the board and the task view agree.
        evidence, found, ok = self._receipt_gate_evidence(
            self._group_closeout_facts(declared),
            self._held_receipts(export_id),
            list(type_facts),
            at_closeout=node == "ritual-closeout",
        )
        return {
            "ok": ok,
            "declared": declared,
            "found": found,
            "summary": None,
            "implicit_code": implicit,
            "alerts": [],
            "evidence": evidence,
        }

    def _receipts(self, export_id: str, task_id: str, errors: list[dict[str, str]]) -> list[dict[str, Any]]:
        """The ReviewDocs whose subject is `doc:<task model>:<task id>` (pinned or not), with the
        `anchor_state` sldb derives when it composes the index (the one the activation rule reads
        on `^subject`), ordered by `created_at` then id. Node receipts (empty subject) are not
        the task's."""
        from sldb.api import load_edge_index

        from deskops.operations import doc_access

        model = export_id.split(":", 1)[0] if ":" in export_id else "TaskDoc"
        subject = f"doc:{model}:{task_id}"
        try:
            nodes = load_edge_index(doc_access.store_path(self.root), include_linked=False).nodes_of_type("ReviewDoc")
        except Exception as exc:
            _error(errors, task_id, f"Review receipts unavailable: {exc}")
            return []
        receipts = [
            {
                "id": str(node.payload.get("id") or ""),
                "kind": str(node.payload.get("kind") or ""),
                "verdict": str(node.payload.get("verdict") or ""),
                "anchor_state": str(node.payload.get("subject__anchor_state") or ""),
                "created_at": str(node.payload.get("created_at") or ""),
            }
            for node in nodes
            if str(node.payload.get("subject") or "").split("@", 1)[0] == subject
        ]
        return sorted(receipts, key=lambda item: (item["created_at"], item["id"]))

    def _lifecycle_nodes(self) -> list[dict[str, Any]]:
        """H5: the lifecycle nodes with their phase and purpose, in graph order.

        The phase is the ritual's suffix and the purpose is its own ``RitualDoc`` text,
        read through ``lifecycle.ritual_state``; a ritual the desk does not carry lists
        with its phase and no purpose."""
        from deskops.operations import lifecycle

        nodes = []
        for node in lifecycle.lifecycle_nodes():
            try:
                state = lifecycle.ritual_state(self.root, node)
            except Exception:
                state = {"phase": node.removeprefix("ritual-"), "purpose": ""}
            nodes.append(
                {"node": node, "phase": str(state.get("phase") or ""), "purpose": str(state.get("purpose") or "")}
            )
        return nodes

    def _row_payload(self, row: dict[str, Any]) -> dict[str, Any]:
        """The board row as the payload a card reads: its fields, with the inherited lists that sldb
        composes (`<field>__effective`, TaskDoc's `__inherits__`) under the `effective_*` names."""
        fields = dict(row["fields"])
        for name in ("pills", "atoms", "references", "tags"):
            fields[f"effective_{name}"] = list(fields.pop(f"{name}__effective", None) or fields.get(name) or [])
        return fields

    def _row_gates(
        self, row: dict[str, Any], task_id: str, node: str, errors: list[dict[str, str]]
    ) -> list[dict[str, Any]]:
        """H1-H3 from the section's `transitions`: the edges sldb found holding, blocked by an error
        finding, or waiting on their condition, in the order the lifecycle declares them."""
        from types import SimpleNamespace

        from deskops.operations import lifecycle

        if not node or node == lifecycle.COMPLETE:
            return []
        try:
            declared = [
                (t.relation_type, t.target)
                for t in lifecycle.transitions_from(self.root, node, snapshot=self.ops.snapshot)
            ]
        except Exception as exc:
            _error(errors, task_id, f"Lifecycle gates unavailable: {exc}")
            return []
        if not declared:
            _error(errors, task_id, f"The desk lifecycle graph declares no transition leaving {node}.")
            return []
        found: dict[tuple[str, str], dict[str, Any]] = {}
        for key, holds in (("holding", True), ("blocked", False), ("waiting", False)):
            for edge in row.get(key) or []:
                if not lifecycle.is_lifecycle_edge(SimpleNamespace(**edge)):
                    continue
                t = lifecycle.transition_of(node, SimpleNamespace(**edge))
                if not t.manual:
                    found.setdefault((t.relation_type, t.target), self._gate(t, holds))
        return [found[key] for key in declared if key in found]

    @staticmethod
    def _gate(t: Any, holds: bool) -> dict[str, Any]:
        from deskops.operations import lifecycle

        return {
            "relation_type": t.relation_type,
            "target": lifecycle.COMPLETE if t.terminal else t.target,
            "condition": t.condition,
            "holds": holds,
            **({"hooks": t.hooks_listing()} if t.raw_hooks else {}),
            **({"findings": list(t.findings)} if t.findings else {}),
        }

    # ------------------------------------------------ the card
    def _pill_refs(self, payload: dict[str, Any]) -> list[tuple[str, str]]:
        """Task pills (source ``task``) plus board-only pills (source ``board``), deduplicated."""
        refs = [(str(p), "task") for p in payload.get("effective_pills") or payload.get("pills") or []]
        seen = {ref for ref, _ in refs}
        refs += [(p, "board") for p in self._board_pills() if p not in seen]
        return refs

    def _card_closeout(
        self,
        row: dict[str, Any],
        stem: str,
        payload: dict[str, Any],
        node: str,
        errors: list[dict[str, str]],
        *,
        detail: bool,
    ) -> dict[str, Any]:
        """Detail cards verify closeout; board cards read the evidence receipts."""
        if detail:
            return self._closeout(stem, node, errors, row["path"])
        return self._closeout_receipts(row["export_id"], payload, node)

    @staticmethod
    def _card_tags(payload: dict[str, Any], fields: dict[str, Any]) -> list[str]:
        """The effective tags (inherited included) the `--tag` filter matches, as strings.

        Board cards read them from the ViewDoc row (`tags__effective`, composed by sldb via
        TaskDoc's `__inherits__`, mapped to `effective_tags` in `_row_payload`); detail cards
        from the H6 payload (`effective_tags`, falling back to the row's `tags__effective`
        that the `task` ViewDoc's `*` already asks for). A task without tags gets `[]`."""
        tags = (
            payload.get("effective_tags")
            or payload.get("tags")
            or fields.get("tags__effective")
            or fields.get("tags")
            or []
        )
        return [str(tag) for tag in tags]

    @staticmethod
    def _namespace_value(tags: list[str], namespace: str) -> str | None:
        """The first ``<namespace>:`` value among `tags` (sorted, like
        `deskops.core.task_view.namespace_of`, which surfaces may not import), or None."""
        prefix = f"{namespace}:"
        values = set()
        for tag in tags:
            if tag.startswith(prefix) and tag.split(":", 1)[1].strip():
                values.add(tag.split(":", 1)[1].strip())
        return sorted(values)[0] if values else None

    def _card(
        self, row: dict[str, Any], errors: list[dict[str, str]], *, detail: bool = False
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        fields = row["fields"]
        stem = Path(row["path"]).stem
        payload = self._effective(stem, row["path"]) if detail else self._row_payload(row)
        task_id = str(fields.get("id") or stem)
        node = str(fields.get("current_node") or "")
        gates = self._gates(stem, task_id, node, errors) if detail else self._row_gates(row, task_id, node, errors)
        tags = self._card_tags(payload, fields)
        card = {
            "id": task_id,
            "title": str(fields.get("title") or ""),
            "status": str(fields.get("status") or ""),
            "current_node": node,
            "task_type": str(fields.get("task_type") or ""),
            "tags": tags,
            "owner": self._namespace_value(tags, "owner"),
            "host": self._namespace_value(tags, "host"),
            "path": row["path"],
            "gates": gates,
            "gates_holding": sum(1 for gate in gates if gate.get("holds")),
            "gates_total": len(gates),
            "closeout": self._card_closeout(row, stem, payload, node, errors, detail=detail),
            "pills": self._pills(self._pill_refs(payload), errors, detail=detail, task=task_id),
            "atoms": self._atoms(self._atom_ids(payload), errors, detail=detail, task=task_id),
        }
        return card, payload

    @staticmethod
    def _phase_ref_id(ref: Any) -> str:
        """A phase task reference (id dict / path / plain id) reduced to the task id."""
        if isinstance(ref, dict):
            ref = ref.get("id") or ref.get("path") or ""
        text = str(ref).strip()
        if text.endswith(".md"):
            text = text[:-len(".md")]
        return text.rsplit("/", 1)[-1]

    def _task_rows_by_ref(self) -> dict[str, dict[str, Any]]:
        """Task rows keyed by every name a phase reference may use (id, stem, name, path)."""
        by_ref: dict[str, dict[str, Any]] = {}
        for row in _rows(self.result, "tasks"):
            for key in (str(row["fields"].get("id") or ""), Path(row["path"]).stem, row["name"], row["path"]):
                if key:
                    by_ref.setdefault(key, row)
        return by_ref

    @staticmethod
    def _phase_task_entry(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        from deskops.operations import lifecycle

        node = str(fields.get("current_node") or "")
        status = str(fields.get("status") or "")
        return {
            "id": str(fields.get("id") or task_id),
            "title": str(fields.get("title") or ""),
            "status": status,
            "current_node": node,
            "complete": node == lifecycle.COMPLETE or status == "closed",
        }

    def _declared_phase_tasks(
        self, phase: dict[str, Any], phase_id: str, by_ref: dict[str, dict[str, Any]], errors: list[dict[str, str]]
    ) -> list[dict[str, Any]]:
        """The phase's declared tasks, resolved by ref; unresolved ones stay listed with empty state."""
        tasks = []
        for ref in phase.get("tasks") or []:
            task_id = self._phase_ref_id(ref)
            row = by_ref.get(str(ref)) or by_ref.get(task_id)
            if row is None:
                _error(errors, task_id, f"Task of phase {phase_id} does not resolve to a task of the desk.")
                tasks.append({"id": task_id, "title": "", "status": "", "current_node": "", "complete": False})
                continue
            tasks.append(self._phase_task_entry(task_id, row["fields"]))
        return tasks

    def _membership_phase_tasks(
        self, phase_id: str, tasks: list[dict[str, Any]]
    ) -> None:
        """Append tasks naming this phase in their own ``phase`` field, not already listed."""
        seen_ids = {task["id"] for task in tasks}
        for row in _rows(self.result, "tasks"):
            fields = row["fields"]
            if str(fields.get("phase") or "") != phase_id or not phase_id:
                continue
            task_id = str(fields.get("id") or Path(row["path"]).stem)
            if task_id in seen_ids:
                continue
            seen_ids.add(task_id)
            tasks.append(self._phase_task_entry(task_id, fields))

    def _board_phases(self, errors: list[dict[str, str]]) -> list[dict[str, Any]]:
        """The Board's declared DAG phases: each phase's tasks with their state (status and
        current node from the tasks section) and whether every task is complete (closed: the
        terminal `complete` node, as `task_lifecycle` declares). A phase task may name its task
        by id or by `desk/tasks/<id>.md` path (`integrate._task_ref_id` reads both); one that
        does not resolve stays listed, with empty state, and goes to `errors`.

        The phases themselves do not come from the ViewDoc row: `phases` is a list of nested
        models and the index projection sldb builds for a view row holds only scalar fields
        and lists of scalars, so this projection reads them from the Board document (the file
        `run_view` selected), like the other aggregates of this module."""
        from deskops.core.models import BoardDoc
        from deskops.operations import doc_access

        try:
            declared = doc_access.read_doc(self.root / BOARD_REF, BoardDoc).get("phases") or []
        except Exception as exc:
            _error(errors, str(BOARD_REF), f"Board phases unavailable: {exc}")
            return []

        by_ref = self._task_rows_by_ref()
        phases = []
        for phase in declared:
            if not isinstance(phase, dict):
                continue
            phase_id = str(phase.get("id") or "")
            tasks = self._declared_phase_tasks(phase, phase_id, by_ref, errors)
            # A task names its phase in its own `phase` field (`deskops edit task`); those
            # memberships join the legacy `Phase.tasks` declaration without rewriting the Board.
            self._membership_phase_tasks(phase_id, tasks)
            integration = phase.get("integration") if isinstance(phase.get("integration"), dict) else {}
            phases.append(
                {
                    "id": phase_id,
                    "tasks": tasks,
                    "complete": bool(tasks) and all(task["complete"] for task in tasks),
                    "integration": {
                        "validation": [str(command) for command in integration.get("validation") or []],
                        "closing_commit": (
                            str(integration["closing_commit"]) if integration.get("closing_commit") else None
                        ),
                    },
                }
            )
        return phases

    # ------------------------------------------------ views
    def board(self) -> dict[str, Any]:
        errors: list[dict[str, str]] = []
        columns = {
            item["node"]: {**item, "in_lifecycle": True, "count": 0, "tasks": []} for item in self._lifecycle_nodes()
        }
        for row in self._board_task_rows(errors):
            try:
                card, _ = self._card(row, errors)
            except Exception as exc:
                _error(errors, row["path"], f"Task does not load: {exc}")
                continue
            node = card["current_node"]
            if node not in columns:
                _error(errors, card["id"], f"current_node '{node}' is not a node of the task lifecycle.")
                columns[node] = {
                    "node": node,
                    "phase": "",
                    "purpose": "",
                    "in_lifecycle": False,
                    "count": 0,
                    "tasks": [],
                }
            columns[node]["tasks"].append(card)
            columns[node]["count"] += 1
        cards = [card for column in columns.values() for card in column["tasks"]]
        return {
            "view": "board",
            "contract": CONTRACT_VERSION,
            "root": str(self.root),
            "board": {
                "path": self.board_row["path"],
                "pills": self._pills([(p, "board") for p in self._board_pills()], errors, detail=False),
            },
            "columns": list(columns.values()),
            "phases": self._board_phases(errors),
            "counts": {
                "tasks": len(cards),
                "by_node": {node: column["count"] for node, column in columns.items()},
                "gates_holding": sum(card["gates_holding"] for card in cards),
                "gates_total": sum(card["gates_total"] for card in cards),
            },
            "errors": errors,
        }

    def _task_next_info(
        self, row: dict[str, Any], card_id: str, errors: list[dict[str, str]]
    ) -> dict[str, Any] | None:
        """H5 next-action info for the task view; a failure is an error entry, not a crash."""
        try:
            report = self.ops.next_action_report(Path(row["path"]).stem)
            return {
                "phase": report.get("phase", ""),
                "ritual": report.get("ritual", ""),
                "next_actions": list(report.get("next_actions") or []),
                "advance_when": list(report.get("advance_when") or []),
            }
        except Exception as exc:
            _error(errors, card_id, f"next_action_report failed: {exc}")
            return None

    @staticmethod
    def _first_str(mapping: dict[str, Any], *keys: str) -> str:
        """First truthy string among ``keys`` in ``mapping`` (``""`` when none)."""
        for key in keys:
            if mapping.get(key):
                return str(mapping[key])
        return ""

    @staticmethod
    def _str_list_values(mapping: dict[str, Any], *keys: str) -> list[str]:
        """Stringified list under the first truthy of ``keys`` (``[]`` when none)."""
        for key in keys:
            if mapping.get(key):
                return [str(v) for v in mapping[key]]
        return []

    def _task_detail(
        self, row: dict[str, Any], card: dict[str, Any], payload: dict[str, Any], errors: list[dict[str, str]]
    ) -> dict[str, Any]:
        fields = row["fields"]
        return {
            **card,
            "on_board": row["path"] in self.computed_task_refs,
            "why": self._first_str(fields, "why"),
            "goal": self._first_str(fields, "goal"),
            "scope": self._first_str(fields, "scope"),
            "implementation_path": self._first_str(fields, "implementation_path"),
            "validation": self._str_list_values(payload, "effective_validation", "validation"),
            "done_when": self._first_str(payload, "effective_done_when", "done_when"),
            "references": self._str_list_values(payload, "effective_references", "references"),
            "files": self._str_list_values(fields, "files"),
            "depends_on": self._str_list_values(fields, "depends_on"),
            "inherits_from": self._str_list_values(fields, "inherits_from"),
            "from_drawer": self._first_str(fields, "from_drawer"),
            "history": self._str_list_values(fields, "history"),
            "receipts": self._receipts(str(row.get("export_id") or ""), card["id"], errors),
        }

    def task(self) -> dict[str, Any]:
        errors: list[dict[str, str]] = []
        rows = _rows(self.result, "task")
        if not rows:
            task_id = (self.result.get("params") or {}).get("id")
            raise ViewError(f"Task '{task_id}' does not resolve: it is not tracked in the desk's store.")
        row = rows[0]
        card, payload = self._card(row, errors, detail=True)
        next_info = self._task_next_info(row, card["id"], errors)
        return {
            "view": "task",
            "contract": CONTRACT_VERSION,
            "root": str(self.root),
            "task": self._task_detail(row, card, payload, errors),
            "next": next_info,
            # The ETag of the ViewDoc's result (GD25): the advance guard of graph_ui.
            "revision": self.result["revision"],
            "errors": errors,
        }


# ---------------------------------------------------------------- drawer and inbox (H10: listed by the store)
def _view_paths(root: Path, view: str, section: str) -> list[Path]:
    """The files the ViewDoc ``view`` lists in ``section`` (``run_view`` on the desk's store), in
    path order; each one is then read for what only its bytes give (markdown, excerpt, revision)."""
    result = run_view(root, view)
    found = result["sections"][section]
    rows = found["rows"] if "rows" in found else [row for group in found["groups"] for row in group["rows"]]
    return [root / row["path"] for row in sorted(rows, key=lambda row: row["path"]) if (root / row["path"]).is_file()]


def _rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root).as_posix()
    except ValueError:
        return str(path)


def drawer_view(root: Path) -> dict[str, Any]:
    from deskops.core.models import TaskDoc
    from deskops.operations import DeskopsOperations, doc_access

    root = Path(root).resolve()
    _require_board(root)
    ops = DeskopsOperations(root)
    errors: list[dict[str, str]] = []
    entries = []
    for path in _view_paths(root, "drawer", "tasks"):
        rel = _rel(root, path)
        try:
            text = ops.drawer._read_markdown(path)
        except Exception as exc:
            _error(errors, rel, f"Drawer file does not parse: {exc}")
            continue
        try:
            doc = doc_access.read_doc(path, TaskDoc)
        except Exception as exc:
            doc = {}
            _error(errors, rel, f"Drawer file is not a valid TaskDoc: {exc}")
        lines = [
            line.strip()
            for line in text["body"].splitlines()
            if line.strip() and not line.lstrip().startswith("#") and not _TEMPLATE_HINT.match(line.strip())
        ]
        entries.append(
            {
                "id": str(doc.get("id") or path.stem),
                "markdown": path.read_text(encoding="utf-8"),
                "title": text["title"],
                "status": str(doc["status"]) if doc.get("status") else None,
                "excerpt": lines[:EXCERPT_LINES],
                "path": rel,
                "command": "deskops add task --root . --from-drawer "
                + shlex.quote(rel)
                + " --title "
                + shlex.quote(text["title"]),
            }
        )
    return {
        "view": "drawer",
        "contract": CONTRACT_VERSION,
        "root": str(root),
        "tasks": entries,
        "count": len(entries),
        "errors": errors,
    }


def inbox_view(root: Path) -> dict[str, Any]:
    from deskops.core.models import InboxNoteDoc
    from deskops.operations import doc_access
    from deskops.surfaces.cli.commands.message import MessageCLI

    root = Path(root).resolve()
    _require_board(root)
    errors: list[dict[str, str]] = []
    reader = MessageCLI()
    notes = []
    for path in _view_paths(root, "inbox", "notes"):
        rel = _rel(root, path)
        try:
            detail = reader._note_detail(path)
        except Exception as exc:
            _error(errors, rel, f"Inbox note does not parse: {exc}")
            continue
        try:
            body = str(doc_access.read_doc(path, InboxNoteDoc).get("body") or "")
        except Exception as exc:
            body = str(detail.get("body") or "")
            _error(errors, rel, f"Inbox note is not a valid InboxNoteDoc; body shown raw: {exc}")
        match = _NOTE_STAMP.match(path.name)
        date = "{}-{}-{}T{}:{}:{}".format(*match.groups()) if match else None
        if date is None:
            _error(errors, rel, "Inbox note filename carries no YYYYMMDD-HHMMSS stamp.")
        status = str(detail.get("status") or "")
        notes.append(
            {
                "id": path.stem,
                "path": rel,
                "kind": str(detail.get("kind") or ""),
                "title": str(detail.get("title") or ""),
                "sender": str(detail.get("sender_project") or ""),
                "target": str(detail.get("target_project") or ""),
                "date": date,
                "status": status,
                "acknowledged": status == "closed",
                "acknowledged_by": detail.get("acknowledged_by"),
                "acknowledged_at": detail.get("acknowledged_at"),
                "body": body,
                # The guard of the inbox actions: sha256 of the note's bytes (H8).
                "revision": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
    return {
        "view": "inbox",
        "contract": CONTRACT_VERSION,
        "root": str(root),
        "notes": notes,
        "count": len(notes),
        "open": sum(1 for note in notes if not note["acknowledged"]),
        "errors": errors,
    }


# ---------------------------------------------------------------- text rendering
def _errors_text(view: dict[str, Any]) -> list[str]:
    return [f"! {item['reference']}: {item['cause']}" for item in view.get("errors") or []]


def _render_board_text(view: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    for column in view["columns"]:
        lines.append(f"{column['node']} ({column['count']})")
        for card in column["tasks"]:
            parts = (
                f"owner:{card['owner']}" if card.get("owner") else "",
                f"host:{card['host']}" if card.get("host") else "",
            )
            where = " ".join(part for part in parts if part)
            lines.append(
                f"  {card['id']} [{card['status']}] gates {card['gates_holding']}/{card['gates_total']} - "
                f"{card['title']}"
                + (f" {where}" if where else "")
            )
    for phase in view.get("phases") or []:
        lines.append(f"phase {phase['id']} {'complete' if phase['complete'] else 'incomplete'}")
        for task in phase["tasks"]:
            lines.append(f"  {task['id']} [{task['status']}] {task['current_node']} - {task['title']}")
    return lines


def _render_task_text(view: dict[str, Any]) -> list[str]:
    task = view["task"]
    lines = [
        f"{task['id']} [{task['status']}] {task['current_node']}",
        task["title"],
    ]
    if task.get("owner") or task.get("host"):
        lines.append(f"owner {task.get('owner') or '-'} host {task.get('host') or '-'}")
    lines.append(f"revision {view['revision']}")
    for gate in task["gates"]:
        lines.append(
            f"  gate {gate['relation_type']} -> {gate['target']}: {'holds' if gate['holds'] else 'pending'} "
            f"({gate['condition'] or 'no condition'})"
        )
    for item in (task.get("closeout") or {}).get("evidence", []):
        lines.append(f"  evidence {item['gate']}: {item['state']}")
    for receipt in task.get("receipts") or []:
        lines.append(
            f"receipt {receipt['id']} {receipt['kind']} {receipt['verdict']} {receipt['anchor_state']} "
            f"{receipt['created_at']}"
        )
    return lines


def _render_drawer_text(view: dict[str, Any]) -> list[str]:
    return [f"{entry['id']} [{entry['status'] or '-'}] {entry['title']}" for entry in view["tasks"]]


def _render_inbox_text(view: dict[str, Any]) -> list[str]:
    lines = []
    for note in view["notes"]:
        alert = " [alert]" if note.get("kind") == "alert" else ""
        lines.append(
            f"{note['id']} [{'ack' if note['acknowledged'] else 'open'}]{alert} {note['sender']} -> "
            f"{note['target']}: {note['title']}"
        )
    return lines


def _render_agents_text(view: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    if view["workers"] is None:
        lines.append(f"workers unavailable: {view['workers_error']}")
    else:
        lines.append(f"live workers: {view['live_workers']}")
        for worker in view["workers"]:
            lines.append(
                f"  {worker.get('pane')} | {worker.get('kind')} | {worker.get('status')} | {worker.get('cwd') or ''}"
            )
    lines.append(f"runs (latest {len(view['runs'])} of {view['runs_total']}):")
    for run in view["runs"]:
        lines.append(f"  {run['task_id']} | {run['mode'] or '-'} | {run['run_dir'] or '-'}")
    return lines


_VIEW_TEXT_RENDERERS = {
    "board": _render_board_text,
    "task": _render_task_text,
    "drawer": _render_drawer_text,
    "inbox": _render_inbox_text,
    "agents": _render_agents_text,
}


def render_text(view: dict[str, Any]) -> str:
    renderer = _VIEW_TEXT_RENDERERS.get(view.get("view"))
    lines = renderer(view) if renderer is not None else []
    return "\n".join([*lines, *_errors_text(view)])


class ViewCLI:
    """Read-only views of a desk for the deskops UI (contract: docs/deskops-ui.md)."""

    def run(self, args: Any) -> int:
        from sldb.api import SLDBError

        fmt = getattr(args, "format", "text")
        root = Path(args.root).resolve()
        try:
            command = args.view_command
            if command == "board":
                payload = board_view(root)
            elif command == "task":
                payload = task_view(root, args.task_id)
            elif command == "drawer":
                payload = drawer_view(root)
            elif command == "inbox":
                payload = inbox_view(root)
            elif command == "agents":
                from deskops.surfaces.view.desk_agents import agents_view

                payload = agents_view(root, runs_limit=getattr(args, "runs", 20), herdr=getattr(args, "herdr", "herdr"))
            else:
                return render_error(f"Unknown view: {command}", fmt, type_name="DomainError")
        except (ViewError, SLDBError, FileNotFoundError, ValueError) as exc:
            return render_error(str(exc), fmt, type_name=type(exc).__name__, text=f"Error: {exc}")
        return render(payload, fmt, render_text)
