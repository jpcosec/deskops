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

    def read_snapshot(self) -> AbstractContextManager[None] | Iterator[None]:
        """Reuse task-independent graph reads for one read-only pass."""
        ...

    def task_record(self, task_id: str, *, path: Path | None = None) -> tuple[Path, dict[str, Any], dict[str, Any]]:
        """``(path, model payload, payload with effective fields)`` of a task, read once per pass."""
        ...

    def task_document(self, task_path: Path) -> str | None:
        """The ``Model:name`` a task's on-transition rules run under, once per pass."""
        ...

    def registered_task_types(self) -> dict[str, type[Any]]:
        """The task type registry of this desk."""
        ...
