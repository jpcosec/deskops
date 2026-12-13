"""The narrow context core services receive from the operations facade (layer D1/R10).

``DeskopsOperations`` (in ``deskops.operations``) implements this protocol
structurally: core services such as tasks, atoms and closure read the desk
root, the shared read snapshot and task records through it, instead of
importing the facade — which would invert the layer direction
(``core`` must not import ``operations``).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import AbstractContextManager
from logging import Logger
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

from deskops.core.lifecycle import ReadSnapshot

if TYPE_CHECKING:
    from deskops.core.closeout_gates import CloseoutGatesService
    from deskops.core.effects import GitRefChecker, ProcessRunner
    from deskops.core.lifecycle import Hook, Transition
    from deskops.core.lifecycle_hooks import HookFailure


class OperationsContext(Protocol):
    """What a core service may ask of the operations facade that built it."""

    root: Path
    desk_root: Path
    logger: Logger
    snapshot: ReadSnapshot | None

    @property
    def closeout_gates(self) -> CloseoutGatesService:
        """The closeout-gates service of the same facade (core service, built by operations)."""
        ...

    @property
    def process_runner(self) -> ProcessRunner:
        """The subprocess adapter the facade injects into core services (layer R1)."""
        ...

    @property
    def git_ref_checker(self) -> GitRefChecker:
        """The git commit resolver the facade injects into the closeout gates (layer R1)."""
        ...

    def tracked_files(self, root: Path) -> list[str]:
        """The versioned files under ``root`` (``git ls-files``), for atom citations."""
        ...

    def find_missing_graph_references(self, root: Path, graph_path: Path | None = None) -> list[Any]:
        """The desk graph's missing-reference findings (the ops graph check, injected)."""
        ...

    def run_hooks(
        self, root: Path, task_id: str, transition: Transition, target: str, hooks: tuple[Hook, ...]
    ) -> HookFailure | None:
        """Run a transition's post-hooks through the runtime adapter (layer R1)."""
        ...

    def read_snapshot(self) -> AbstractContextManager[None] | Iterator[None]:
        """Reuse task-independent graph reads for one read-only pass."""
        ...

    def task_record(self, task_id: str, *, path: Path | None = None) -> tuple[Path, dict[str, Any], dict[str, Any]]:
        """``(path, model payload, payload with effective fields)`` of a task, read once per pass."""
        ...

    def task_document(self, task_path: Path) -> str | None:
        """The ``Model:name`` a task's on-transition rules run under, once per pass."""
        ...

    def ensure_workspace(self) -> None:
        """Seed this facade's desk (the ``DeskSeeder`` effect, injected by operations)."""
        ...

    def seed_desk(self, root: Path, *, apply: bool = True, restore_managed: bool = False) -> Any:
        """Scaffold ``root``'s desk through the ops seeder (the facade is its own DeskSeeder)."""
        ...

    def apply_desk_includes(self, root: Path) -> list[str]:
        """Track every declared desk document of ``root`` the store does not track yet."""
        ...

    def pending_desk_includes(self, root: Path) -> list[tuple[str, str]]:
        """``(model, path)`` of every declared document of ``root`` not tracked yet."""
        ...

    def registered_task_types(self) -> dict[str, type[Any]]:
        """The task type registry of this desk."""
        ...
