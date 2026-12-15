"""Protocols for the effects core services need but must not perform themselves (layer R1).

Core decides; ``deskops.runtime`` executes (git, subprocesses, the review engine) and
``deskops.ops`` seeds and checks the graph. The operations facade injects those
implementations, so no module in ``deskops.core`` imports ``subprocess`` or a higher
layer. Each protocol here is the narrowest shape of one effect: a process run, a
commit resolution, the tracked-file listing citations need, a hook chain, the graph
missing-reference check and the task-contract digest the review receipts record.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from deskops.core.lifecycle import Hook, Transition
    from deskops.core.lifecycle_hooks import HookFailure


@dataclass(frozen=True, slots=True)
class ProcessResult:
    """One finished process: exit code (None on timeout), captured text output."""

    returncode: int | None
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False


class ProcessRunner(Protocol):
    """Run one argv without a shell, capturing stdout/stderr as text."""

    def run(
        self,
        argv: list[str],
        *,
        cwd: Path | None = None,
        input: str | None = None,
        stdin_devnull: bool = False,
        timeout: int | None = None,
        env: Mapping[str, str] | None = None,
    ) -> ProcessResult:
        """Run ``argv``; a timeout comes back as ``timed_out`` instead of raising.

        ``env``, when given, replaces the child's environment (as in ``subprocess``)."""
        ...


class GitRefChecker(Protocol):
    """Resolve a commit reference and test ancestry in the repository rooted at ``root``."""

    def resolve_commit(self, root: Path, reference: str) -> str:
        """The full sha ``reference`` names, or ``""`` when it does not resolve to a commit."""
        ...

    def is_ancestor(self, root: Path, ancestor: str, descendant: str) -> bool:
        """Whether ``ancestor`` is ``descendant`` or one of its ancestors."""
        ...

    def path_ever_existed(self, root: Path, relative_path: str) -> bool | None:
        """Whether git history knows ``relative_path`` under ``root``; None when it cannot tell
        (``root`` is not a git repository). A task closed by closeout was committed before its
        file was removed, so a closed dependency has history while a typo never did."""
        ...


#: The versioned files under a root, as ``git ls-files`` lists them (relative names).
TrackedFiles = Callable[[Path], list[str]]

#: The sldb ``__contract__`` digest of a task document's markdown.
ContractSha256 = Callable[[str], str]


class DeskSeeder(Protocol):
    """Scaffold a desk and track its declared includes (implemented in ``deskops.ops``)."""

    def seed_desk(self, root: Path, *, apply: bool = True, restore_managed: bool = False) -> Any:
        """Write the desk's declared folders, seeds and default namespaces."""
        ...

    def apply_desk_includes(self, root: Path) -> list[str]:
        """Track every declared desk document the store does not track yet."""
        ...

    def pending_desk_includes(self, root: Path) -> list[tuple[str, str]]:
        """``(model, path)`` of every declared document not tracked yet."""
        ...


class HookRunner(Protocol):
    """Run a transition's post-hooks in order (implemented in ``deskops.runtime``)."""

    def run_hooks(
        self, root: Path, task_id: str, transition: Transition, target: str, hooks: tuple[Hook, ...]
    ) -> HookFailure | None:
        """None when every hook succeeds, else the failure of the first that did not."""
        ...


class GraphMissingCheckError(RuntimeError):
    """The graph missing check could not read its input (the ops checker's error, by contract)."""


class GraphMissingChecker(Protocol):
    """The graph missing-reference findings of a desk (implemented in ``deskops.ops``)."""

    def __call__(self, root: Path, graph_path: Path | None = None) -> list[Any]:
        """Missing references of the desk graph, plus a ``--graph`` file's when given."""
        ...
