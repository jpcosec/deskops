"""Task lifecycle service: create, list, show, advance, next, and the task type registry.

TaskDoc reads go only through sldb's ``extract_payload``; this service never
overlays a regex parse on top of the model. Document storage (read/write/track,
selector resolution, the task payload with its inherited context) is
``deskops.core.doc_access``; the lifecycle graph is ``deskops.core.lifecycle``.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from deskops.core import doc_access, lifecycle
from deskops.core.atom_tags import load_namespaces, package_namespaces
from deskops.core.errors import UsageError
from deskops.core.lifecycle import TransitionResult
from deskops.core.models import BoardDoc, PillDoc, TaskDoc
from deskops.core.models.task_types import TASK_TYPE_MODELS, canonical_task_type_name
from deskops.core.models.validation import validated
from deskops.core.operations_context import OperationsContext
from deskops.core.specs import compile_task_spec
from deskops.core.task_view import Task, host_of, namespace_values, owner_of
from deskops.core.workflow.next_actions import render_workflow_mermaid


def _tag_filter(host: str | None = None, tags: Any = None) -> list[str]:
    """The wanted ``namespace:value`` filters: ``host=`` is an alias for ``host:<v>``.

    ``namespace:none`` asks for tasks without any tag of that namespace (generalizes
    ``host="none"``). A bare tag without ``namespace:`` is a usage error.
    """
    wanted: list[str] = []
    if tags is not None:
        raw = [tags] if isinstance(tags, str) else list(tags)
        for tag in raw:
            text = str(tag).strip()
            if not text:
                continue
            namespace, sep, value = text.partition(":")
            if not sep or not namespace.strip() or not value.strip():
                raise ValueError(f"Invalid tag filter {text!r}: expected namespace:value (for example owner:jp).")
            wanted.append(f"{namespace.strip()}:{value.strip()}")
    if host is not None:
        wanted.append(f"host:{str(host).strip()}")
    return wanted


def validated_tag_filters(root: Path, tags: Any = None) -> list[str] | None:
    """The ``--tag`` filters, each checked against the store's declared tag namespaces.

    An undeclared namespace (or a value without ``namespace:``) is a usage error
    (exit 2) naming the declared namespaces. A store that declares none falls back
    to the package declaration every desk gets on ``deskops desk update --apply``.
    """
    if not tags:
        return None
    tags = [tags] if isinstance(tags, str) else list(tags)
    declared = load_namespaces(root) or {item.name: item for item in package_namespaces()}
    for tag in tags:
        text = str(tag).strip()
        namespace, sep, value = text.partition(":")
        if not sep or not namespace.strip() or not value.strip():
            raise UsageError(f"Invalid --tag {text!r}: expected NAMESPACE:VALUE (for example owner:jp).")
        if namespace.strip() not in declared:
            raise UsageError(
                f"Unknown tag namespace '{namespace.strip()}' in --tag {text!r}: "
                f"the store declares: {', '.join(sorted(declared)) or '(none)'}."
            )
    return [str(tag) for tag in tags]


def _matches_tags(tags: Any, wanted: list[str]) -> bool:
    """Whether tags satisfy every wanted ``namespace:value`` filter (AND).

    ``namespace:none`` holds when the task carries no tag of that namespace.
    """
    tag_list = [str(tag) for tag in tags or []]
    for spec in wanted:
        namespace, _, value = spec.partition(":")
        if value.lower() == "none":
            if namespace_values(tag_list, namespace):
                return False
        elif spec not in tag_list:
            return False
    return True


def _filter_tasks(tasks: list[Task], wanted: list[str]) -> list[Task]:
    return [task for task in tasks if _matches_tags(task.effective_tags or task.tags, wanted)]


def _selection_reason(explicit_selector: str | None, wanted: list[str]) -> str:
    if explicit_selector:
        return "task selected by explicit selector"
    if wanted:
        return f"task selected from the board tasks matching tags {', '.join(wanted)}"
    return "task selected from the single board route"


def _next_task_details(payload: dict[str, Any]) -> dict[str, Any]:
    tags = payload.get("effective_tags") or payload.get("tags") or []
    return {
        "id": payload["id"],
        "title": payload["title"],
        "status": payload["status"],
        "current_node": payload.get("current_node", ""),
        "task_type": payload.get("task_type", ""),
        "host": host_of(tags),
        "owner": owner_of(tags),
        "inherits_from": list(payload.get("inherits_from") or []),
        "depends_on": [str(dep) for dep in payload.get("depends_on") or []],
    }


@dataclass(slots=True)
class TaskBundle:
    task_id: str
    task_path: Path


def registered_task_types(root: Path) -> dict[str, type[Any]]:
    """task_type name -> model class: the factory types plus desk-local types in the store.

    A desk adds its own types as ``desk/models/*.py`` subclasses; ``desk update --apply``
    registers them with ``pythonpath`` = the desk root. Factory types are importable directly
    and are merged in first, so local modules never shadow them.
    """
    registry: dict[str, type[Any]] = dict(TASK_TYPE_MODELS)
    store_dir = root / ".sldb"
    if store_dir.exists():
        try:
            from sldb.api import resolve_model_ref

            from deskops.core.store_models import registered_model_entries

            entries = registered_model_entries(store_dir)
            pythonpath = str(doc_access.desk_root(root))
            for name, entry in entries.items():
                if name in registry:
                    continue
                model_ref = getattr(entry, "model_ref", "") or ""
                if not model_ref:
                    continue
                try:
                    cls = resolve_model_ref(model_ref, pythonpath=pythonpath)
                except Exception:
                    continue
                if not isinstance(cls, type) or not issubclass(cls, TaskDoc):
                    continue
                field = cls.model_fields.get("task_type")
                default = getattr(field, "default", None)
                if default not in (None, ""):
                    registry[str(default)] = cls
        except Exception:
            pass
    return registry


class TasksService:
    def __init__(self, root: Path, operations: OperationsContext) -> None:
        self._ops = operations
        self.root = operations.root
        self.desk_root = operations.desk_root
        self.logger = operations.logger
        self._task_type_registry: dict[str, type[Any]] | None = None

    def registered_task_types(self) -> dict[str, type[Any]]:
        """The task type registry of this desk, read once per service instance."""
        if self._task_type_registry is None:
            self._task_type_registry = registered_task_types(self.root)
        return self._task_type_registry

    # ---------------------------------------------------------------- create
    def create_task_bundle(self, raw_payload: dict[str, Any]) -> TaskBundle:
        """Write one task; it routes on the computed Board by existing in desk/tasks/. Its lifecycle is the desk's graph
        (deskops/lifecycle.py), so nothing else is written per task."""
        self._ops.ensure_workspace()
        # A task's closeout evidence is declared by its type, not written into the task. The
        # task is stored under its type's model so `model <= TaskCodeDoc` finds it.
        raw_task_type = str(raw_payload.get("task_type") or "").strip()
        registry = self.registered_task_types()
        task_type = raw_task_type if raw_task_type in registry else canonical_task_type_name(raw_task_type)
        type_model = registry.get(task_type) or registry.get("task.code") or TaskDoc
        compiled = compile_task_spec({**raw_payload, "task_type": task_type}, entry_node=lifecycle.entry_node())
        validated(type_model, compiled.task_payload)
        task_id = compiled.task_payload["id"]
        task_path = self._task_path(task_id)

        with doc_access.desk_transaction(self.root, defer_reindex=True):
            doc_access.create_doc(self.root, task_path, type_model, compiled.task_payload, task_id)
        return TaskBundle(task_id=task_id, task_path=task_path)

    def bind_pill_to_task(self, task_selector: str, pill_selector: str) -> tuple[doc_access.DocumentRecord, str, bool]:
        self._ops.ensure_workspace()
        task_path = doc_access.resolve_artifact_selector(
            self.root, "artifact.task", self.desk_root / "tasks", task_selector
        )
        pill_path = doc_access.resolve_artifact_selector(
            self.root, "artifact.pill", self.desk_root / "contexts", pill_selector
        )
        task_payload = doc_access.read_doc(task_path, TaskDoc)
        doc_access.read_doc(pill_path, PillDoc)
        pill_ref = str(pill_path.relative_to(self.root))
        pills = list(task_payload.get("pills") or [])
        record = doc_access.DocumentRecord(
            kind="task", doc_id=str(task_payload.get("id", task_path.stem)), path=task_path
        )
        if pill_ref in pills:
            return record, pill_ref, False
        task_payload["pills"] = [*pills, pill_ref]
        doc_access.write_doc(self.root, task_path, TaskDoc, task_payload)
        return record, pill_ref, True

    # ---------------------------------------------------------------- read
    def list_tasks(self, host: str | None = None, tags: Any = None) -> list[Task]:
        """Every task matching every ``tags=["namespace:value", ...]`` filter (AND).

        ``host=`` is an alias for ``tags=["host:<host>"]``; ``"<namespace>:none"``
        (or ``host="none"``) asks for tasks without any tag of that namespace.
        Inherited (effective) tags count, as they do for ``Task.host``.
        """
        wanted = _tag_filter(host=host, tags=tags)
        task_dir = self.desk_root / "tasks"
        if not task_dir.exists():
            if not self.desk_root.exists():
                raise FileNotFoundError(f"Desk root not found at {self.desk_root}. Run 'deskops init' to initialize.")
            return []
        if doc_access.has_store(self.root):
            tasks = self._indexed_tasks(doc_access.load_indexed_tasks(self.root))
        else:
            tasks = self._disk_tasks(task_dir)
        return _filter_tasks(tasks, wanted)

    def _indexed_tasks(self, pairs: Any) -> list[Task]:
        raw_by_id: dict[str, tuple[Path, dict[str, Any]]] = {}
        for path, raw in pairs:
            doc_id = str(raw.get("id") or path.stem)
            raw_by_id.setdefault(doc_id, (path, raw))
            raw_by_id.setdefault(path.stem, (path, raw))
        cache: dict[str, dict[str, Any]] = {}
        tasks: list[Task] = []
        for path, raw in pairs:
            try:
                task_id = str(raw.get("id") or path.stem)
                payload = doc_access.resolve_task_payload(
                    self.root, task_id, path=path, cache=cache, raw_payload=raw, raw_by_id=raw_by_id,
                )
                tasks.append(doc_access.hydrate_task(payload))
            except Exception as e:
                print(f"Warning: Failed to load task {path}: {e}", file=sys.stderr)
        return tasks

    def _disk_tasks(self, task_dir: Path) -> list[Task]:
        tasks = []
        for path in sorted(task_dir.glob("task-*.md")):
            try:
                tasks.append(doc_access.load_task(self.root, path.stem))
            except Exception as e:
                print(f"Warning: Failed to load task {path}: {e}", file=sys.stderr)
        return tasks

    def show_task(self, task_id: str) -> tuple[Task | None, list[dict[str, Any]]]:
        """The task and the lifecycle transitions leaving its current node, each with
        whether its condition holds now (empty when the graph is missing or the task is
        complete)."""
        with self._ops.read_snapshot():
            try:
                task_path, payload, effective = self._ops.task_record(task_id)
            except FileNotFoundError:
                return None, []
            task = doc_access.hydrate_task(effective)
            return task, self._lifecycle_gates(task, task_path, payload)

    def _lifecycle_gates(
        self, task: Task, task_path: Path | None = None, payload: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        if not task.current_node or task.current_node == lifecycle.COMPLETE:
            return []
        try:
            transitions = lifecycle.transitions_from(self.root, task.current_node, snapshot=self._ops.snapshot)
        except Exception:
            return []
        if task_path is None or payload is None:
            task_path, payload, _ = self._ops.task_record(task.id)
        findings = self._transition_findings(task_path, payload)
        # An error finding of the task's on_transition rules holds every edge back (as
        # sldb's edges_holding does), so such a gate does not hold whatever its condition says.
        blocked = any(f.get("level") == "error" for f in findings)
        return [
            {
                "relation_type": t.relation_type,
                "target": lifecycle.COMPLETE if t.terminal else t.target,
                "condition": t.condition,
                "holds": not blocked and lifecycle.condition_holds(t.condition, payload),
                **({"hooks": t.hooks_listing()} if t.raw_hooks else {}),
                **({"findings": findings} if findings else {}),
            }
            for t in transitions
        ]

    def _transition_findings(self, task_path: Path, payload: dict[str, Any]) -> list[dict[str, Any]]:
        """The findings of the task's ``on_transition`` rules (sldb GO08): what blocks the gate
        leaving its node, as ``show`` and ``next`` print them; empty for an untracked task."""
        document = self._ops.task_document(task_path)
        if document is None:
            return []
        try:
            findings = lifecycle.transition_findings(self.root, document, payload, snapshot=self._ops.snapshot)
        except Exception:
            findings = []
        # N7: the activation rules' `all(depends_on: status = "closed")` holds vacuously over
        # a dependency that does not exist (sldb omits missing documents), so a typo'd id must
        # be named here as what holds the activation edge back.
        if str(payload.get("current_node") or lifecycle.entry_node()) == lifecycle.entry_node():
            missing = self._nonexistent_dependencies(payload)
            if missing:
                findings = [
                    *findings,
                    {
                        "level": "error",
                        "code": "nonexistent_dependency",
                        "subject": document,
                        "what": "depends_on names task(s) that do not exist: "
                        + ", ".join(missing)
                        + '; all(depends_on: status = "closed") requires every dependency to exist and be closed',
                    },
                ]
        return findings

    def _transition_hooks(self, node: str) -> dict[str, list[dict[str, Any]]]:
        """relation_type -> the post-hooks of each transition leaving ``node`` that declares any."""
        if not node or node == lifecycle.COMPLETE:
            return {}
        try:
            transitions = lifecycle.transitions_from(self.root, node, snapshot=self._ops.snapshot)
        except Exception:
            return {}
        return {t.relation_type: t.hooks_listing() for t in transitions if t.raw_hooks}

    def render_next_action_diagram(self) -> str:
        return render_workflow_mermaid(lifecycle.lifecycle_nodes(), lifecycle.lifecycle_transitions(self.root))

    def next_action_report(
        self, task_selector: str | None = None, host: str | None = None, tags: Any = None
    ) -> dict[str, Any]:
        """The next action report; without a selector, ``tags``/``host`` restrict the board routes
        to tasks matching every ``namespace:value`` filter (AND; ``host=`` is an alias for
        ``host:<v>`` and ``"<namespace>:none"`` means no tag of that namespace)."""
        wanted = _tag_filter(host=host, tags=tags)
        board_path = self.desk_root / "tasks" / "Board.md"
        board_ref = str(board_path.relative_to(self.root))
        explicit_selector = task_selector
        task_selector, early = self._board_selection(task_selector, board_path, board_ref, wanted)
        if early is not None:
            return early
        task_path = self._next_task_path(task_selector, board_path)
        payload = doc_access.resolve_task_payload(self.root, task_path.stem)
        state = lifecycle.ritual_state(self.root, str(payload.get("current_node") or ""))
        findings = self._transition_findings(task_path, dict(payload)) if payload.get("current_node") else []
        hooks = self._transition_hooks(str(payload.get("current_node") or ""))
        pills = list(
            dict.fromkeys(
                [*self._board_pills(board_path), *list(payload.get("effective_pills") or payload.get("pills") or [])]
            )
        )
        sources = {
            "task": str(task_path.relative_to(self.root)),
            "board": str(board_path.relative_to(self.root)),
            "workflow": state.get("ritual", ""),
        }
        why = [
            _selection_reason(explicit_selector, wanted),
            f"current_node {payload.get('current_node', '')} matched ritual {state['id']} in {sources['workflow']}",
            "pills merged from desk/tasks/Board.md and the task",
            f"source task: {sources['task']}",
            f"source board: {sources['board']}",
            f"source workflow: {sources['workflow']}",
        ]
        return {
            "task": _next_task_details(payload),
            "open_dependencies": self._open_dependencies(payload),
            "phase": state["phase"],
            "ritual": state.get("ritual", ""),
            "pills": pills,
            "next_actions": list(state.get("next_actions") or []),
            "advance_when": list(state.get("advance_when") or []),
            "findings": findings,
            **({"hooks": hooks} if hooks else {}),
            "why": why,
            "sources": sources,
        }

    def _board_selection(
        self, task_selector: str | None, board_path: Path, board_ref: str, wanted: list[str]
    ) -> tuple[str | None, dict[str, Any] | None]:
        """(selected selector, early report) picking a task from the board when none was given."""
        if task_selector:
            return task_selector, None
        task_refs = doc_access.board_task_refs(self.root, board_path)
        if wanted:
            task_refs = [
                task_ref for task_ref in task_refs if _matches_tags(self._board_task_tags(task_ref), wanted)
            ]
        if not task_refs:
            return task_selector, {
                "kind": "no_board_task",
                "board": board_ref,
                "suggested_commands": [
                    "deskops list tasks --root .",
                    "deskops promote inbox-to-drawer-task <selector> --root .",
                    'deskops add task --root . --title "..." ...',
                ],
            }
        if len(task_refs) > 1:
            return task_selector, {
                "kind": "multiple_board_tasks",
                "board": board_ref,
                "tasks": [self._board_task_summary(ref) for ref in task_refs],
                "suggested_commands": ["deskops next <task-id> --root .", "deskops list tasks --root ."],
            }
        if wanted:
            # The single route left by the tag filter is selected by its own ref; the
            # board as a whole may route more tasks than that one.
            return Path(str(task_refs[0])).stem, None
        return task_selector, None

    def _board_task_summary(self, task_ref: Any) -> dict[str, Any]:
        path = self.root / str(task_ref)
        payload = doc_access.read_doc(path, TaskDoc)
        tags = payload.get("effective_tags") or payload.get("tags") or []
        return {
            "id": str(payload.get("id") or path.stem),
            "status": str(payload.get("status") or ""),
            "title": str(payload.get("title") or ""),
            "host": host_of(tags),
            "owner": owner_of(tags),
        }

    def _open_dependencies(self, payload: dict[str, Any]) -> list[dict[str, str]]:
        """The task's ``depends_on`` entries not yet closed, by id and title.

        The activation rules require ``all(depends_on: status = "closed")``, so a
        dependency whose status is not ``closed`` is what holds the task back;
        naming it here is what ``next`` prints. A closed task's file is removed
        at closeout, so one that no longer resolves is not listed.
        """
        open_dependencies: list[dict[str, str]] = []
        seen: set[str] = set()
        for raw_dep in payload.get("depends_on") or []:
            dep = str(raw_dep).strip()
            if not dep or dep in seen:
                continue
            seen.add(dep)
            selector = Path(dep).stem if dep.endswith(".md") else dep
            try:
                path = doc_access.resolve_artifact_selector(
                    self.root, "artifact.task", self.desk_root / "tasks", selector
                )
                dep_payload = doc_access.read_doc(path, TaskDoc)
            except Exception:
                # Closing a task removes its file, so a dependency that no longer
                # resolves may be closed-and-gone; only one that never existed
                # (N7) is open here.
                if self._is_nonexistent_dependency(dep):
                    open_dependencies.append({"id": selector, "title": "", "status": "missing"})
                continue
            status = str(dep_payload.get("status") or "")
            if status != "closed":
                open_dependencies.append(
                    {
                        "id": str(dep_payload.get("id") or path.stem),
                        "title": str(dep_payload.get("title") or ""),
                        "status": status,
                    }
                )
        return open_dependencies

    def _nonexistent_dependencies(self, payload: dict[str, Any]) -> list[str]:
        """``depends_on`` entries that resolve to no task and never existed (N7), as declared."""
        missing: list[str] = []
        seen: set[str] = set()
        for raw_dep in payload.get("depends_on") or []:
            dep = str(raw_dep).strip()
            if not dep or dep in seen:
                continue
            seen.add(dep)
            if self._is_nonexistent_dependency(dep):
                missing.append(dep)
        return missing

    def _is_nonexistent_dependency(self, dep: str) -> bool:
        """Whether ``dep`` names no task file and no task that ever existed.

        A closed task's file is removed at closeout, so an unresolved dependency may be
        closed-and-gone (its git history remains: closeout commits its body before removing
        it) or a typo that never existed; only the second is nonexistent. Without a git
        history to tell them apart, the dependency keeps the old behaviour.
        """
        selector = Path(dep).stem if dep.endswith(".md") else dep.removeprefix("task:")
        if (self.desk_root / "tasks" / f"{selector}.md").exists():
            return False
        if (self.desk_root / "drawer" / "tasks" / f"{selector}.md").exists():
            return False
        return self._task_ever_existed(selector) is False

    def _task_ever_existed(self, selector: str) -> bool | None:
        """True/False from git history; None when the root is not a git repository."""
        checker = getattr(self._ops, "git_ref_checker", None)
        path_ever_existed = getattr(checker, "path_ever_existed", None)
        if path_ever_existed is None:
            return None
        checked = False
        for folder in (self.desk_root / "tasks", self.desk_root / "drawer" / "tasks"):
            try:
                relative = (folder / f"{selector}.md").resolve().relative_to(self.root.resolve())
            except ValueError:
                continue
            existed = path_ever_existed(self.root, relative.as_posix())
            if existed:
                return True
            checked = checked or existed is False
        return False if checked else None

    # ---------------------------------------------------------------- advance
    def advance_task(self, task_id: str, back_reason: str | None = None) -> tuple[Task | None, TransitionResult | None]:
        """Take the task's next transition with sldb's ``take_transition`` (``lifecycle.take``).

        A dry run comes first: an edge that would close the task is not taken (the only closing
        entry point is ``deskops closeout commit``) and a malformed hook fails before any write.
        The edge's hooks run after the write; when one fails the task file goes back to its bytes
        before the transition and the store re-reads it.
        """
        try:
            task_path = doc_access.resolve_glob(self.root, self.desk_root / "tasks", task_id)
        except FileNotFoundError:
            return None, None
        payload = doc_access.read_doc(task_path, TaskDoc)
        node = str(payload.get("current_node") or lifecycle.entry_node())
        status = str(payload.get("status") or "")
        if back_reason is None and node == lifecycle.entry_node():
            # N7: `all(depends_on: status = "closed")` holds vacuously for a dependency that
            # does not exist, so activation must refuse it before sldb's rules are asked.
            missing = self._nonexistent_dependencies(payload)
            if missing:
                names = ", ".join(missing)
                return doc_access.hydrate_task(payload), TransitionResult(
                    node,
                    status,
                    False,
                    True,
                    f"Dependencies that do not exist: {names}. "
                    'all(depends_on: status = "closed") requires every dependency to exist and be closed.',
                )
        document = lifecycle.task_document(self.root, task_path)
        planned = lifecycle.take(self.root, document, node, status, back_reason=back_reason, dry_run=True)
        if not planned.progressed:
            return doc_access.hydrate_task(payload), planned
        if planned.current_node == lifecycle.COMPLETE:
            self.logger.info(f"Task {task_id} reached the closure gate; deferring to closeout commit.")
            return doc_access.hydrate_task(payload), self._closure_required(task_id, payload)
        original = task_path.read_bytes()
        result = lifecycle.take(self.root, document, node, status, back_reason=back_reason)
        doc_access.forget_index(self.root)
        advanced = doc_access.read_doc(task_path, TaskDoc)
        transition = result.transition
        failure = (
            self._ops.run_hooks(self.root, task_id, transition, result.current_node, transition.hooks)
            if result.progressed and transition is not None
            else None
        )
        if failure is not None:
            # Only the task goes back (status, current_node, history); what a hook wrote elsewhere stays.
            self._restore(task_path, document, original)
            self.logger.info(f"Hook {failure.hook} failed advancing task {task_id}; the task is back at {node}")
            return doc_access.hydrate_task(payload), TransitionResult(
                node, status, False, True, failure.finding(transition.relation_type)
            )
        self.logger.info(f"Advanced task {task_id} to node {advanced.get('current_node')}")
        return doc_access.hydrate_task(advanced), result

    def _restore(self, task_path: Path, document: str | None, original: bytes) -> None:
        """The task file back to ``original`` and the store's entry re-read from it."""
        from sldb.api import track_document_file

        task_path.write_bytes(original)
        if document is not None:
            model, name = document.split(":", 1)
            track_document_file(
                lifecycle._store(self.root), model, task_path, name, lifecycle.package_pythonpath(), force=True
            )
        doc_access.forget_index(self.root)

    @staticmethod
    def _closure_required(task_id: str, payload: dict[str, Any]) -> TransitionResult:
        node = str(payload.get("current_node") or "")
        status = str(payload.get("status") or "")
        message = (
            f"Task {task_id} closes with 'deskops closeout commit --task {task_id} "
            f"--run-dir <runs/subagents/dir>' or 'deskops closeout commit --task {task_id} "
            f"--no-run --reason <why>'."
        )
        return TransitionResult(node, status, False, True, message)

    # ---------------------------------------------------------------- paths
    def _task_path(self, task_id: str) -> Path:
        return self.desk_root / "tasks" / f"{task_id}.md"

    def _next_task_path(self, task_selector: str | None, board_path: Path) -> Path:
        if task_selector:
            return doc_access.resolve_artifact_selector(
                self.root, "artifact.task", self.desk_root / "tasks", task_selector
            )
        task_refs = doc_access.board_task_refs(self.root, board_path)
        if not task_refs:
            raise FileNotFoundError("No active tasks routed by desk/tasks/Board.md")
        if len(task_refs) > 1:
            raise ValueError("Multiple active tasks are routed; pass a task selector")
        return self.root / str(task_refs[0])

    def _board_task_tags(self, task_ref: Any) -> list[str]:
        """A board task's effective (inherited included) tags, for the tag filter."""
        path = self.root / str(task_ref)
        try:
            payload = doc_access.resolve_task_payload(self.root, path.stem, path=path)
        except Exception:
            payload = doc_access.read_doc(path, TaskDoc)
        return list(payload.get("effective_tags") or payload.get("tags") or [])

    def _board_pills(self, board_path: Path) -> list[str]:
        try:
            board_payload = doc_access.read_doc(board_path, BoardDoc)
        except Exception:
            return []
        return [str(pill) for pill in board_payload.get("pills") or []]
