"""Run the post-hooks of a lifecycle transition (``attributes.hooks`` of its RelationDoc).

``deskops advance task`` runs a transition's hooks after it persisted the transition,
through the ``HookRunner`` protocol in ``deskops.core.effects`` (implemented in
``deskops.runtime.hooks``): core keeps only the failure record and the log path. One log
per advance, ``runs/hooks/<task id>/<relation_type>-<AAAAMMDDTHHMMSSZ>.log``, records each
hook that ran. The first hook that exits non-zero or exceeds its timeout stops the chain.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

HOOKS_RUNS_DIR = Path("runs") / "hooks"


@dataclass(frozen=True, slots=True)
class HookFailure:
    hook: str
    #: The exit code, or None when the hook ran out of time.
    exit_code: int | None
    timeout: int
    log: str

    @property
    def outcome(self) -> str:
        return f"timeout tras {self.timeout} s" if self.exit_code is None else f"codigo de salida {self.exit_code}"

    def finding(self, relation_type: str) -> str:
        """The error finding ``deskops advance`` prints (``finding_line`` format)."""
        return (
            f"error: [lifecycle/hook-failed] {relation_type}: hook '{self.hook}' fallo: {self.outcome}; log: {self.log}"
        )


def log_path(task_id: str, relation_type: str, now: datetime | None = None) -> Path:
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    return HOOKS_RUNS_DIR / task_id / f"{relation_type}-{stamp}.log"
