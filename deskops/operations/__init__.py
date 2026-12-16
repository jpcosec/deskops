"""The facade of one desk: every operation the CLI and the UIs call, as one call each.

``DeskopsOperations`` builds the arguments and delegates to the service that owns the
operation (tasks, atoms, closure, drawer, closeout gates), to ``deskops.core.doc_access`` for
plain document reads and writes, or to ``deskops.core.lifecycle``. No logic lives here.
"""

from __future__ import annotations

import importlib
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any

from deskops.core import doc_access, lifecycle
from deskops.core.atoms import AtomCreateResult, AtomMergeResult, AtomValidationRecord
from deskops.core.closure import CloseoutGateReport
from deskops.core.doc_access import (
    ARTIFACT_MODELS,
    ARTIFACT_PATHS,
    ARTIFACT_SUBJECTS,
    DocumentRecord,
    RepoTaskRoute,
    slugify,
)
from deskops.core.lifecycle import ReadSnapshot, TransitionResult
from deskops.core.models.adr import ADR_TYPE
from deskops.core.paths import data_path
from deskops.core.task_view import Task
from deskops.core.tasks import TaskBundle

if TYPE_CHECKING:
    from deskops.core.atoms import AtomsService
    from deskops.core.closeout_gates import CloseoutGatesService
    from deskops.core.closure import ClosureService
    from deskops.core.drawer import DrawerService
    from deskops.core.effects import GitRefChecker, ProcessRunner
    from deskops.core.lifecycle import Hook
    from deskops.core.lifecycle_hooks import HookFailure
    from deskops.core.review import ReviewService
    from deskops.core.tasks import TasksService

__all__ = [
    "ARTIFACT_MODELS",
    "ARTIFACT_PATHS",
    "ARTIFACT_SUBJECTS",
    "AtomCreateResult",
    "AtomMergeResult",
    "AtomValidationRecord",
    "CloseoutGateReport",
    "DeskopsOperations",
    "DocumentRecord",
    "RepoTaskRoute",
    "TaskBundle",
    "slugify",
]


class DeskopsOperations:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.desk_root = self.root / "desk"
        self.spec_root = data_path("spec")
        self.snapshot: ReadSnapshot | None = None
        self._drawer: DrawerService | None = None
        self._tasks: TasksService | None = None
        self._closeout_gates: CloseoutGatesService | None = None
        self._closure: ClosureService | None = None
        self._atoms: AtomsService | None = None
        self._process_runner: ProcessRunner | None = None
        self._git_ref_checker: GitRefChecker | None = None
        self._setup_logging()

    def _setup_logging(self) -> None:
        log_file = self.root / ".deskops.log"
        self.logger = logging.getLogger("deskops")
        self.logger.setLevel(logging.DEBUG)
        if not self.logger.handlers:
            fh = logging.FileHandler(log_file)
            fh.setLevel(logging.DEBUG)
            formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
            fh.setFormatter(formatter)
            self.logger.addHandler(fh)

    @contextmanager
    def read_snapshot(self) -> Iterator[None]:
        """Reuse task-independent graph reads for the duration of one read-only pass.

        Inside the block, the closeout graph context and the lifecycle transitions
        leaving each node are computed once and shared by every task read. The caller
        promises not to write the desk inside the block; nesting reuses the outer one.
        """
        if self.snapshot is not None:
            yield
            return
        self.snapshot = ReadSnapshot()
        try:
            with doc_access.desk_read_session(self.root):
                yield
        finally:
            self.snapshot = None

    # ---------------------------------------------------------------- services
    # ------------------------------------------------------------- effects (R1)
    @property
    def process_runner(self) -> ProcessRunner:
        if self._process_runner is None:
            from deskops.runtime.process_runner import SubprocessRunner

            self._process_runner = SubprocessRunner()
        return self._process_runner

    @property
    def git_ref_checker(self) -> GitRefChecker:
        if self._git_ref_checker is None:
            from deskops.runtime.git_refs import GitRefChecker as _GitRefChecker

            self._git_ref_checker = _GitRefChecker()
        return self._git_ref_checker

    def tracked_files(self, root: Path) -> list[str]:
        from deskops.runtime.git_files import list_tracked_files

        return list_tracked_files(root)

    def find_missing_graph_references(self, root: Path, graph_path: Path | None = None) -> list[Any]:
        from deskops.core.effects import GraphMissingCheckError
        from deskops.ops.graph.checks import GraphMissingCheckError as OpsGraphMissingCheckError
        from deskops.ops.graph.checks import find_missing_graph_references

        try:
            return find_missing_graph_references(root, graph_path)
        except OpsGraphMissingCheckError as exc:
            raise GraphMissingCheckError(str(exc)) from exc

    def run_hooks(
        self, root: Path, task_id: str, transition: Any, target: str, hooks: tuple[Hook, ...]
    ) -> HookFailure | None:
        from deskops.runtime.hooks import run_hooks

        return run_hooks(root, task_id, transition, target, hooks)

    def review_service(self) -> ReviewService:
        from deskops.core.review import ReviewService
        from deskops.runtime.scion import task_contract_sha256

        return ReviewService(self.root, runner=self.process_runner, contract_sha256=task_contract_sha256)

    @property
    def closeout_gates(self) -> CloseoutGatesService:
        if self._closeout_gates is None:
            from deskops.core.closeout_gates import CloseoutGatesService

            self._closeout_gates = CloseoutGatesService(self.root, git_refs=self.git_ref_checker)
        return self._closeout_gates

    @property
    def closure(self) -> ClosureService:
        if self._closure is None:
            from deskops.core.closure import ClosureService

            self._closure = ClosureService(self.root, self)
        return self._closure

    @property
    def drawer(self) -> DrawerService:
        if self._drawer is None:
            from deskops.core.drawer import DrawerService

            self._drawer = DrawerService(self.root)
        return self._drawer

    @property
    def tasks(self) -> TasksService:
        if self._tasks is None:
            from deskops.core.tasks import TasksService

            self._tasks = TasksService(self.root, self)
        return self._tasks

    @property
    def atoms(self) -> AtomsService:
        if self._atoms is None:
            from deskops.core.atoms import AtomsService

            self._atoms = AtomsService(self.root, self)
        return self._atoms

    # ---------------------------------------------------------------- documents
    # ------------------------------------------------------------- seeding (D2)
    def seed_desk(self, root: Path, *, apply: bool = True, restore_managed: bool = False) -> Any:
        from deskops.ops.desk_seed import seed_desk

        return seed_desk(root, apply=apply, restore_managed=restore_managed)

    def apply_desk_includes(self, root: Path) -> list[str]:
        from deskops.ops.desk_seed import apply_desk_includes

        return apply_desk_includes(root)

    def pending_desk_includes(self, root: Path) -> list[tuple[str, str]]:
        from deskops.ops.desk_seed import pending_desk_includes

        return pending_desk_includes(root)

    def ensure_workspace(self) -> None:
        self.seed_desk(self.root)

    def write_lifecycle_graph(self, root: Path | None = None) -> list[str]:
        return lifecycle.write_lifecycle_graph(self.root if root is None else root, seeder=self)

    def create_artifact(self, artifact_id: str, raw_payload: dict[str, Any]) -> DocumentRecord:
        if artifact_id == "artifact.atom" and raw_payload.get("atom_type") == ADR_TYPE:
            from deskops.core.adr import create_adr

            return create_adr(self.root, raw_payload, seeder=self)
        return doc_access.create_artifact(self.root, artifact_id, raw_payload, seeder=self)

    def edit_artifact_field(self, subject: str, selector: str, field: str, raw_value: str) -> DocumentRecord:
        return doc_access.edit_artifact_field(self.root, subject, selector, field, raw_value)

    def list_artifacts(self, artifact_id: str) -> list[dict[str, Any]]:
        return doc_access.list_artifacts(self.root, artifact_id)

    def show_artifact(self, artifact_id: str, doc_id: str) -> dict[str, Any]:
        return doc_access.show_artifact(self.root, artifact_id, doc_id)

    def list_repo_task_routes(self) -> list[RepoTaskRoute]:
        return doc_access.list_repo_task_routes(self.root)

    # ---------------------------------------------------------------- tasks
    def registered_task_types(self) -> dict[str, type[Any]]:
        return self.tasks.registered_task_types()

    def create_task_bundle(self, raw_payload: dict[str, Any]) -> TaskBundle:
        return self.tasks.create_task_bundle(raw_payload)

    def bind_pill_to_task(self, task_selector: str, pill_selector: str) -> tuple[DocumentRecord, str, bool]:
        return self.tasks.bind_pill_to_task(task_selector, pill_selector)

    def list_tasks(self, host: str | None = None, tags: list[str] | None = None) -> list[Task]:
        return self.tasks.list_tasks(host=host, tags=tags)

    def task_record(self, task_id: str, *, path: Path | None = None) -> tuple[Path, dict[str, Any], dict[str, Any]]:
        """``(path, model payload, payload with effective fields)`` of a task, read once per pass.

        Inside ``read_snapshot`` the record is kept under the resolved path, the file stem and
        the requested id; the payload cache also covers the tasks it inherits from. ``path``
        lets a caller that already has the file (a view row) skip resolving the selector again.
        """
        snapshot = self.snapshot
        resolved = Path(path).resolve() if path is not None else None
        keys = [str(resolved)] if resolved is not None else [str(task_id)]
        if resolved is not None:
            keys += [resolved.stem, str(task_id)]
        if snapshot is not None:
            for key in keys:
                if key in snapshot.task_records:
                    return snapshot.task_records[key]
        if resolved is None:
            resolved = doc_access.resolve_task_path(self.root, task_id)
        raw = doc_access.read_doc(resolved, doc_access.ARTIFACT_MODELS["artifact.task"])
        payload = doc_access.resolve_task_payload(
            self.root,
            resolved.stem,
            path=resolved,
            cache=snapshot.task_payloads if snapshot is not None else None,
            raw_payload=raw,
        )
        record = (resolved, raw, payload)
        if snapshot is not None:
            for key in [str(resolved), resolved.stem, str(task_id), str(payload.get("id") or "")]:
                if key:
                    snapshot.task_records[key] = record
        return record

    def task_document(self, task_path: Path) -> str | None:
        """The ``Model:name`` a task's on_transition rules run under, once per pass."""
        snapshot = self.snapshot
        key = str(Path(task_path).resolve())
        if snapshot is not None and key in snapshot.task_documents:
            return snapshot.task_documents[key]
        document = lifecycle.task_document(self.root, Path(task_path))
        if snapshot is not None:
            snapshot.task_documents[key] = document
        return document

    def show_task(self, task_id: str) -> tuple[Task | None, list[dict[str, Any]]]:
        return self.tasks.show_task(task_id)

    def task_prompt(
        self,
        role: str,
        task_id: str,
        *,
        name: str = "",
        run_dir: str = "",
        runtime: str = "scion",
        quick_gates: list[str] | None = None,
        worktree: Path | None = None,
        role_body: str = "",
    ) -> str:
        """El prompt de una tarea para un rol: tarea y contexto, lo que ``advance`` exige y la entrega del rol.

        Una sola vista del núcleo (``deskops.prompt_view.build_task_prompt``): ``dispatch start``
        escribe exactamente este texto en ``prompt.md``, con o sin ``--only-prompt``.
        """
        from deskops.core.prompt_view import build_task_prompt, paseo_role_instructions, render_task_view

        task, gates = self.show_task(task_id)
        if task is None:
            raise FileNotFoundError(f"tarea no encontrada: {task_id}")
        task_path = doc_access.resolve_task_path(self.root, task_id)
        preamble = ""
        if runtime == "paseo":
            preamble = paseo_role_instructions(role, task_id, run_dir, self.root, role_body)
        return build_task_prompt(
            role=role,
            task_id=task_id,
            task_view=render_task_view(task, gates),
            task_text=task_path.read_text(encoding="utf-8"),
            preamble=preamble,
            quick_gates=quick_gates,
            worktree=worktree,
            root=self.root,
            name=name,
            runtime=runtime,
        )

    def advance_task(self, task_id: str, back_reason: str | None = None) -> tuple[Task | None, TransitionResult | None]:
        return self.tasks.advance_task(task_id, back_reason=back_reason)

    def next_action_report(
        self, task_selector: str | None = None, host: str | None = None, tags: list[str] | None = None
    ) -> dict[str, Any]:
        return self.tasks.next_action_report(task_selector, host=host, tags=tags)

    def render_next_action_diagram(self) -> str:
        return self.tasks.render_next_action_diagram()

    # ---------------------------------------------------------------- closeout
    def verify_task_closeout(
        self,
        task_selector: str,
        *,
        task_path: Path | None = None,
        write_receipts: bool = False,
        run_dir: str | Path | None = None,
    ) -> dict[str, Any]:
        return self.closure.verify_task_closeout(
            task_selector, task_path=task_path, write_receipts=write_receipts, run_dir=run_dir
        )

    def closeout_commit(
        self,
        task_id: str,
        *,
        run_dir: str | Path | None = None,
        reason: str | None = None,
        paths: list[str] | None = None,
        message: str | None = None,
        run_id: str | None = None,
        session: str | None = None,
    ) -> dict[str, Any]:
        """La operación ``closeout commit``: una sola ruta, con run enlazado o manual (``--no-run``).

        Devuelve el sobre del outcome (`exit_code` + `messages`) que la CLI imprime; es la
        misma decisión de rutas que `CloseoutCLI._commit` aplicaba sobre `ClosureService`.
        """
        if run_dir and reason is not None:
            return {"exit_code": 1, "messages": ["Pass either run_dir or reason, not both."]}
        if run_dir:
            outcome = self.closure.close_with_run(
                task_id, run_dir=run_dir, paths=paths, run_id=run_id, session=session, message=message
            )
        else:
            outcome = self.closure.close_manual(task_id, reason=reason or "", paths=paths, message=message)
        return {"exit_code": outcome.exit_code, "messages": list(outcome.messages)}

    # ---------------------------------------------------------------- review
    def review_status(self, target: str | None = None) -> list[dict[str, Any]]:
        return self.review_service().status(target)

    def review_dispose(self, review_id: str, verdict: str, reason: str) -> dict[str, Any]:
        return self.review_service().dispose(review_id, verdict, reason)

    def review_record(
        self,
        task_id: str,
        kind: str,
        evidence: list[str] | None = None,
        reason: str = "",
        operator: str | None = None,
    ) -> dict[str, Any]:
        return self.review_service().record_receipt(task_id, kind, list(evidence or []), reason, operator)

    # ---------------------------------------------------------------- drawer
    def resolve_drawer_source(self, selector: str) -> Path:
        return self.drawer.resolve_drawer_source(selector)

    def attach_drawer_source(self, payload: dict[str, Any], drawer_file: Path) -> dict[str, Any]:
        return self.drawer.attach_drawer_source(payload, drawer_file)

    # ---------------------------------------------------------------- atoms
    def atom_folder_axis(self) -> str | None:
        return self.atoms.atom_folder_axis()

    def list_atoms(
        self,
        axis_value: str | None = None,
        conv: str | None = None,
        atom_type: str | None = None,
        include_all: bool = False,
    ) -> tuple[str | None, list[dict[str, Any]]]:
        return self.atoms.list_atoms(axis_value, conv, atom_type, include_all)

    def reorganize_atoms(self, *, dry_run: bool = False) -> dict[str, Any]:
        return self.atoms.reorganize_atoms(dry_run=dry_run)

    def validate_atoms(self, selector: str | None = None) -> list[dict[str, Any]]:
        return self.atoms.validate_atoms(selector)

    def delete_atom(
        self,
        selector: str,
        *,
        force: bool = False,
        reason: str | None = None,
        refs: list[str] | None = None,
    ) -> DocumentRecord:
        return self.atoms.delete_atom(selector, force=force, reason=reason, refs=refs)

    def create_atom_from_source(
        self,
        atom_id: str,
        *,
        five_wh_one_plus: str,
        title: str | None = None,
        tags: list[str] | None = None,
        from_pill: str | None = None,
        from_graph: str | None = None,
        from_diagram: str | None = None,
        graph_path: str | None = None,
    ) -> AtomCreateResult:
        return self.atoms.create_atom_from_source(
            atom_id,
            five_wh_one_plus=five_wh_one_plus,
            title=title,
            tags=tags,
            from_pill=from_pill,
            from_graph=from_graph,
            from_diagram=from_diagram,
            graph_path=graph_path,
        )

    def merge_atom(
        self,
        selector: str,
        *,
        into_selector: str,
        force: bool = False,
    ) -> AtomMergeResult:
        return self.atoms.merge_atom(selector, into_selector=into_selector, force=force)

    # ---------------------------------------------------------------- queue
    def queue_add(self, kind: str, task_id: str | None, transition: str | None) -> str | None:
        from deskops.runtime.queue import enqueue

        return enqueue(self.root, kind, task_id, transition)

    def queue_run(self, run_all: bool, *, notify_failure: Any = None) -> int:
        from deskops.runtime.queue import run_queue

        return run_queue(self.root, run_all, notify_failure)

    def queue_list(self) -> dict[str, list[dict[str, Any]]]:
        from deskops.runtime.queue import list_jobs

        return list_jobs(self.root)

    def queue_set_job_field(self, job: str, field: str, raw_value: str) -> str:
        from deskops.runtime.queue import set_job_field

        return set_job_field(self.root, job, field, raw_value)

    # ---------------------------------------------------------------- dispatch/initializer (D4)
    def dispatch_start(self, role: str, task_id: str, *, only_prompt: bool = False) -> int:
        from deskops.runtime.dispatch import start

        return start(self.root, role, task_id, only_prompt=only_prompt, prompt_factory=self.task_prompt)

    def dispatch_reap(self, task_id: str) -> int:
        from deskops.runtime.dispatch import reap

        return reap(self.root, task_id)

    def initialize_desk(self, *, agents: bool = False, executable: str = "herdr") -> Any:
        from deskops.runtime.initializer import initialize_desk

        return initialize_desk(
            self.root, agents=agents, executable=executable, task_count=lambda: len(self.list_tasks())
        )

    def integrate_task(self, task_id: str, dry_run: bool, phase_id: str | None = None) -> int:
        from deskops.runtime.integrate import integrate

        return integrate(
            self.root, task_id, dry_run, phase_id=phase_id, find_missing=self.find_missing_graph_references
        )

    def retire_document(self, target: str, reason: str, refs: list[str], *, force: bool = False) -> Any:
        from deskops.core.retire import retire_document

        return retire_document(self.root, target, reason, refs, force=force, git_refs=self.git_ref_checker)

    # ------------------------------------------------- daily surface operations (MCP)
    def drawer_remove(self, selector: str, *, force: bool = False, reason: str | None = None, refs: Any = None) -> Any:
        return self.drawer.remove_entry(selector, force=force, reason=reason, refs=list(refs or []))

    def promote_inbox_to_drawer_task(self, selector: str, title: str | None, parse_sections: Any) -> Any:
        return self.drawer.promote_inbox_to_drawer_task(selector, title, parse_sections=parse_sections)

    def issue_list(self, status: str = "all") -> Any:
        from deskops.core.issues import list_issues

        return list_issues(self.root, status)

    def issue_close(self, selector: str, reason: str, ref: str | None = None, *, force: bool = False) -> Any:
        from datetime import date

        from deskops.core.issues import close_issue, find_issue

        return close_issue(
            find_issue(self.root, selector), reason, ref, date.today().isoformat(), root=self.root, force=force
        )

    def runs_list(self, task_id: str | None = None, host: str | None = None) -> list[dict[str, Any]]:
        from deskops.core.runs import list_runs

        return list_runs(self.root, task_id=task_id, host=host)

    def runs_register(self, task_id: str, **kwargs: Any) -> dict[str, Any]:
        from deskops.core.runs import register_run

        return register_run(self.root, task_id=task_id, **kwargs)

    def review_run_task(self, mode: str, task_id: str, **kwargs: Any) -> dict[str, Any]:
        return self.review_service().run_task(mode, task_id, **kwargs)

    def review_run_doc(self, selector: str, **kwargs: Any) -> dict[str, Any]:
        return self.review_service().run_doc(selector, **kwargs)

    def review_run_nodes(self, plan_dir: str, ids: Any, **kwargs: Any) -> list[dict[str, Any]]:
        return self.review_service().run_nodes(plan_dir, list(ids or []), **kwargs)

    def _closeout_envelope(self, outcome: Any) -> dict[str, Any]:
        return {"exit_code": outcome.exit_code, "messages": list(outcome.messages)}

    def closeout_supersede(
        self, task_id: Any, *, reason: str = "", refs: Any = None, paths: Any = None, message: str | None = None
    ) -> dict[str, Any]:
        tasks = list(task_id) if isinstance(task_id, (list, tuple)) else [task_id]
        if len(tasks) > 1:
            outcome = self.closure.close_superseded_many(tasks, reason=reason, refs=refs)
        else:
            outcome = self.closure.close_superseded(tasks[0], reason=reason, refs=refs, paths=paths, message=message)
        return self._closeout_envelope(outcome)

    def closeout_defer(
        self, task_id: str, *, reason: str = "", refs: Any = None, paths: Any = None, message: str | None = None
    ) -> dict[str, Any]:
        return self._closeout_envelope(
            self.closure.defer_task(task_id, reason=reason, refs=refs, paths=paths, message=message)
        )

    def closeout_retire(self, task_id: str, *, reason: str = "", refs: Any = None) -> dict[str, Any]:
        return self._closeout_envelope(self.closure.close_retired(task_id, reason=reason, refs=refs))

    def closeout_resolved_by(self, task_id: str, **kwargs: Any) -> dict[str, Any]:
        return self._closeout_envelope(self.closure.close_resolved_by(task_id, **kwargs))

    def atom_citations(self, *, write: bool = False) -> Any:
        return self.atoms.atom_citations(write=write)

    def domain_tree(self) -> Any:
        from deskops.core.domain_tree import DomainTree

        return DomainTree(self.root, seeder=self)

    def desk_replace(self, path: str, old: str, new: str, *, count: int = 1) -> Any:
        from deskops.core.replace import replace_text

        return replace_text(self.root, path, old, new, count=count)

    def graph_neighbors(self, node_id: str, graph: str | Path | None = None) -> dict[str, Any]:
        from deskops.ops.graph.view import graph_neighbors, graph_view

        return graph_neighbors(graph_view(self.root, Path(graph) if graph else None), node_id)

    def graph_missing(self, graph: str | Path | None = None) -> Any:
        return self.find_missing_graph_references(self.root, Path(graph) if graph else None)

    # ---------------------------------------------------------------- private helpers
    def _atom_doc_path(self, atom_id: str, tags: list[str]) -> Path:
        return doc_access.atom_doc_path(self.root, atom_id, tags)


# ------------------------------------------------- surface-facing re-exports (R8)
# The surfaces (``deskops.surfaces``) reach core/ops/runtime only through this
# package: the names below are the operations contract they import (services,
# checks and adapters of the lower layers, resolved lazily so importing the
# facade stays cheap and cycle-free). ``doc_access`` and ``lifecycle`` above are
# already module attributes.
_SURFACE_EXPORTS: dict[str, tuple[str, str | None]] = {
    "absolute_paths": ("deskops.ops.absolute_paths", None),
    "add_namespace": ("deskops.core.atom_tags", "add_namespace"),
    "apply_tag_migration": ("deskops.ops.tag_migration", "apply_tag_migration"),
    "apply_desk_includes": ("deskops.ops.desk_seed", "apply_desk_includes"),
    "artifact_id_pattern": ("deskops.core.specs.compiler", "artifact_id_pattern"),
    "artifact_status_default": ("deskops.core.specs.compiler", "artifact_status_default"),
    "artifact_tags_default": ("deskops.core.specs.compiler", "artifact_tags_default"),
    "build_self_reflection_report": ("deskops.ops.graph.self_reflection", "build_self_reflection_report"),
    "CLOSEOUT_EVIDENCE_VOCABULARY": ("deskops.core.closeout_gates", "CLOSEOUT_EVIDENCE_VOCABULARY"),
    "close_issue": ("deskops.core.issues", "close_issue"),
    "ClosureService": ("deskops.core.closure", "ClosureService"),
    "CloseoutEvidenceError": ("deskops.core.closeout_gates", "CloseoutEvidenceError"),
    "DEFAULT_ENGINE": ("deskops.core.review", "DEFAULT_ENGINE"),
    "DEFAULT_EXECUTOR_ROLE": ("deskops.runtime.scion", "DEFAULT_EXECUTOR_ROLE"),
    "DEFAULT_TESTER_ROLE": ("deskops.runtime.scion", "DEFAULT_TESTER_ROLE"),
    "declare_desk_graph": ("deskops.ops.desk_seed", "declare_desk_graph"),
    "declare_renaming_globs": ("deskops.ops.desk_seed", "declare_renaming_globs"),
    "desk_seed": ("deskops.ops.desk_seed", None),
    "desk_seed_text": ("deskops.ops.desk_seed", "desk_seed_text"),
    "DomainTree": ("deskops.core.domain_tree", "DomainTree"),
    "DrawerService": ("deskops.core.drawer", "DrawerService"),
    "drift_check_knowledge_surfaces": ("deskops.ops.graph.self_reflection", "drift_check_knowledge_surfaces"),
    "drift_check_role_docs": ("deskops.core.materializers.roles", "drift_check_role_docs"),
    "drift_check_runtime_bindings": ("deskops.core.materializers.runtime_profiles", "drift_check_runtime_bindings"),
    "ecosystem_registry_dir": ("deskops.core.identity", "ecosystem_registry_dir"),
    "ensure_herdr_server": ("deskops.runtime.initializer", "ensure_herdr_server"),
    "ensure_target_directory": ("deskops.ops.desk_inspection", "ensure_target_directory"),
    "ENV_CONFIG_FILE": ("deskops.runtime.scion", "ENV_CONFIG_FILE"),
    "EXTERNAL_TASK_TYPE": ("deskops.ops.foreign_files", "EXTERNAL_TASK_TYPE"),
    "find_issue": ("deskops.core.issues", "find_issue"),
    "find_context_root": ("deskops.core.identity", "find_context_root"),
    "find_local_store": ("deskops.core.identity", "find_local_store"),
    "find_missing_graph_references": ("deskops.ops.graph.checks", "find_missing_graph_references"),
    "find_registered_desk": ("deskops.core.identity", "find_registered_desk"),
    "finding_line": ("deskops.core.lifecycle", "finding_line"),
    "Findings": ("deskops.ops.doctor_findings", "Findings"),
    "foreign_repositories": ("deskops.ops.foreign_files", "foreign_repositories"),
    "GraphMissingCheckError": ("deskops.ops.graph.checks", "GraphMissingCheckError"),
    "GraphReadError": ("deskops.ops.graph.view", "GraphReadError"),
    "GraphSnapshotCapabilityError": ("deskops.ops.graph.export", "GraphSnapshotCapabilityError"),
    "graph_neighbors": ("deskops.ops.graph.view", "graph_neighbors"),
    "graph_view": ("deskops.ops.graph.view", "graph_view"),
    "group_agents_by_workspace": ("deskops.runtime.grouping", "group_agents_by_workspace"),
    "HerdrClient": ("deskops.runtime.herdr", "HerdrClient"),
    "HerdrProvider": ("deskops.runtime.herdr", "HerdrProvider"),
    "HookDefinitionError": ("deskops.core.lifecycle", "HookDefinitionError"),
    "hooks_from_text": ("deskops.core.lifecycle", "hooks_from_text"),
    "initialize_desk": ("deskops.runtime.initializer", "initialize_desk"),
    "inspect_desk": ("deskops.ops.desk_inspection", "inspect_desk"),
    "invalid_document_findings": ("deskops.ops.doctor_findings", "invalid_document_findings"),
    "invalid_task_findings": ("deskops.ops.doctor_findings", "invalid_task_findings"),
    "invalid_task_paths": ("deskops.ops.doctor_findings", "invalid_task_paths"),
    "legacy_frontmatter_keys": ("deskops.ops.migrations.task_migrations", "legacy_frontmatter_keys"),
    "legacy_tag_registry_pending": ("deskops.ops.migrations.store_migrations", "legacy_tag_registry_pending"),
    "legacy_task_states": ("deskops.ops.migrations.task_migrations", "legacy_task_states"),
    "LifecycleGraphMissing": ("deskops.core.lifecycle", "LifecycleGraphMissing"),
    "list_issues": ("deskops.core.issues", "list_issues"),
    "list_runs": ("deskops.core.runs", "list_runs"),
    "load_ecosystem_registry": ("deskops.core.identity", "load_ecosystem_registry"),
    "load_repository_registry": ("deskops.core.identity", "load_repository_registry"),
    "load_saved_graph_snapshot": ("deskops.ops.graph.export", "load_saved_graph_snapshot"),
    "load_saved_networkx_snapshot": ("deskops.ops.graph.export", "load_saved_networkx_snapshot"),
    "load_saved_self_reflection_report": ("deskops.ops.graph.self_reflection", "load_saved_self_reflection_report"),
    "load_scion_context": ("deskops.runtime.scion", "load_scion_context"),
    "materialize_adr": ("deskops.core.materializers.adr", "materialize_adr"),
    "materialize_role_docs": ("deskops.core.materializers.roles", "materialize_role_docs"),
    "materialize_scion_template": ("deskops.runtime.scion", "materialize_scion_template"),
    "migrate_desk": ("deskops.ops.desk_inspection", "migrate_desk"),
    "migrate_legacy_frontmatter_keys": ("deskops.ops.migrations.task_migrations", "migrate_legacy_frontmatter_keys"),
    "migrate_legacy_task_states": ("deskops.ops.migrations.task_migrations", "migrate_legacy_task_states"),
    "missing_tracked_document_names": ("deskops.ops.migrations.store_migrations", "missing_tracked_document_names"),
    "moved_model_contracts": ("deskops.ops.migrations.store_migrations", "moved_model_contracts"),
    "MODEL_REFS": ("deskops.ops.bootstrap", "MODEL_REFS"),
    "modeled_desk_markdown_docs": ("deskops.ops.desk_inspection", "modeled_desk_markdown_docs"),
    "moved_documents": ("deskops.ops.doctor_findings", "moved_documents"),
    "networkx_path_for_snapshot": ("deskops.ops.graph.export", "networkx_path_for_snapshot"),
    "normalize_declared_evidence": ("deskops.core.closeout_gates", "normalize_declared_evidence"),
    "old_layout_message": ("deskops.ops.migrations.sldb_layout", "old_layout_message"),
    "open_foreign_tasks": ("deskops.ops.foreign_files", "open_foreign_tasks"),
    "order_evidence_kinds": ("deskops.core.closeout_gates", "order_evidence_kinds"),
    "pending_desk_includes": ("deskops.ops.desk_seed", "pending_desk_includes"),
    "pending_local_task_type_models": ("deskops.ops.migrations.task_migrations", "pending_local_task_type_models"),
    "plan_tag_migration": ("deskops.ops.tag_migration", "plan_tag_migration"),
    "pr_task_root": ("deskops.runtime.dispatch", "pr_task_root"),
    "print_findings": ("deskops.ops.doctor_findings", "print_findings"),
    "queue": ("deskops.runtime.queue", None),
    "read_store_check": ("deskops.ops.doctor_findings", "read_store_check"),
    "REPORT_DERIVED_NAME": ("deskops.ops.graph.self_reflection", "REPORT_DERIVED_NAME"),
    "record_retirement": ("deskops.core.retire", "record_retirement"),
    "record_scion_run": ("deskops.runtime.scion", "record_scion_run"),
    "REGISTER": ("deskops.ops.doctor_findings", "REGISTER"),
    "register_local_task_type_models": ("deskops.ops.migrations.task_migrations", "register_local_task_type_models"),
    "register_run": ("deskops.core.runs", "register_run"),
    "reindex_stale_documents": ("deskops.ops.tag_migration", "reindex_stale_documents"),
    "replace_text": ("deskops.core.replace", "replace_text"),
    "resolve_registered_repo_by_root": ("deskops.core.identity", "resolve_registered_repo_by_root"),
    "resolve_registered_root": ("deskops.core.identity", "resolve_registered_root"),
    "retired_deskops_models": ("deskops.ops.desk_inspection", "retired_deskops_models"),
    "RUN_INDEX": ("deskops.core.runs", "RUN_INDEX"),
    "run_supervise_loop": ("deskops.runtime.supervise", "run_supervise_loop"),
    "run_targeted_tests": ("deskops.ops.targeted_tests", "run_targeted_tests"),
    "seed_desk": ("deskops.ops.desk_seed", "seed_desk"),
    "SNAPSHOT_DERIVED_NAME": ("deskops.ops.graph.export", "SNAPSHOT_DERIVED_NAME"),
    "seed_drift": ("deskops.ops.doctor_findings", "seed_drift"),
    "SLDBBootstrap": ("deskops.ops.bootstrap", "SLDBBootstrap"),
    "stale_semantic_documents": ("deskops.ops.tag_migration", "stale_semantic_documents"),
    "summarize": ("deskops.ops.tag_migration", "summarize"),
    "SuperviseOutcome": ("deskops.runtime.supervise", "SuperviseOutcome"),
    "LEGACY_TAG_REGISTRY": ("deskops.ops.migrations.store_migrations", "LEGACY_TAG_REGISTRY"),
    "sync_tag_declaration": ("deskops.core.atom_tags", "sync_tag_declaration"),
    "task_warning": ("deskops.ops.foreign_files", "task_warning"),
    "validated_tag_filters": ("deskops.core.tasks", "validated_tag_filters"),
    "template_placeholders": ("deskops.core.doc_access", "template_placeholders"),
    "UNKNOWN_PROJECT_IDENTITY": ("deskops.core.identity", "UNKNOWN_PROJECT_IDENTITY"),
    "EcosystemIdentity": ("deskops.core.identity", "EcosystemIdentity"),
    "wake_identity": ("deskops.runtime.wake", "wake_identity"),
    "WAKE_JOB_KIND": ("deskops.runtime.wake", "WAKE_JOB_KIND"),
    "write_graph_snapshot": ("deskops.ops.graph.export", "write_graph_snapshot"),
    "write_lifecycle_graph": ("deskops.core.lifecycle", "write_lifecycle_graph"),
    "write_self_reflection_report": ("deskops.ops.graph.self_reflection", "write_self_reflection_report"),
    "verificar_checkout": ("deskops.runtime.message_git", "verificar_checkout"),
    "commitear_nota": ("deskops.runtime.message_git", "commitear_nota"),
}


def __getattr__(name: str) -> Any:
    """Resolve a surface-facing re-export (see ``_SURFACE_EXPORTS``) lazily."""
    target = _SURFACE_EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_path, attr = target
    module = importlib.import_module(module_path)
    return module if attr is None else getattr(module, attr)
