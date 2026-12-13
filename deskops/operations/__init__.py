"""The facade of one desk: every operation the CLI and the UIs call, as one call each.

``DeskopsOperations`` builds the arguments and delegates to the service that owns the
operation (tasks, atoms, closure, drawer, closeout gates), to ``deskops.doc_access`` for
plain document reads and writes, or to ``deskops.lifecycle``. No logic lives here.
"""

from __future__ import annotations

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

    def list_tasks(self, host: str | None = None) -> list[Task]:
        return self.tasks.list_tasks(host=host)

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

    def next_action_report(self, task_selector: str | None = None, host: str | None = None) -> dict[str, Any]:
        return self.tasks.next_action_report(task_selector, host=host)

    def render_next_action_diagram(self) -> str:
        return self.tasks.render_next_action_diagram()

    # ---------------------------------------------------------------- closeout
    def verify_task_closeout(self, task_selector: str, *, task_path: Path | None = None) -> dict[str, Any]:
        return self.closure.verify_task_closeout(task_selector, task_path=task_path)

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
    def queue_add(self, kind: str, task_id: str | None, transition: str | None) -> str:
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

    # ---------------------------------------------------------------- private helpers
    def _atom_doc_path(self, atom_id: str, tags: list[str]) -> Path:
        return doc_access.atom_doc_path(self.root, atom_id, tags)
