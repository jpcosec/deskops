"""``RunDoc``: one supervised agent execution attempt and its outcome."""

from pydantic import Field, field_validator
from sldb.api import StructuredNLDoc

from ._template import template as _template


class RunDoc(StructuredNLDoc):
    """One supervised agent execution attempt: ``run-<agent>`` / ``run-<agent>-a2``."""

    __references__ = ["task_id", "role_id"]
    __semantics__ = {"type": ["workflow", "run"], "class": ["execution"], "workspace": ["desk", "runs"]}
    __template__ = _template("RunDoc")

    id: str = Field(
        description="Stable run identifier, 'run-<agent_slug>' for attempt 1, 'run-<agent_slug>-a2' for attempt 2."
    )
    title: str = Field(description="Short human-readable label for the run.")
    summary: str = Field(description="Short summary of what this run attempted and its result.")
    task_id: str = Field(description="TaskDoc identifier this run executed against.")
    role_id: str = Field(description="RoleDoc identifier that was dispatched for this run.")
    kind: str = Field(description="Runtime binary identifier used for this run, matching RuntimeProfileDoc.kind.")
    run_dir: str = Field(
        description="Path to the run evidence directory under runs/subagents/, relative to the project root."
    )
    herdr_pane_id: str = Field(
        default="",
        description="Herdr pane identifier the agent ran in; empty if not recorded or the pane no longer exists.",
    )
    session_path: str = Field(
        default="",
        description="Path to the session/transcript file produced by the runtime, relative to the project root.",
    )
    session_sha256: str = Field(
        default="",
        description="SHA-256 digest of the session file at the time it was last recorded, matching the closeout "
        "commit trailer.",
    )
    started_at: str = Field(description="ISO 8601 timestamp when the run started.")
    intent_at: str = Field(
        default="", description="ISO 8601 timestamp when the runtime template recorded the dispatch intent."
    )
    dispatch_confirmed_at: str = Field(
        default="", description="ISO 8601 timestamp when the agent was observed in Scion; empty until confirmed."
    )
    external_ref: str = Field(default="", description="External reference of the run, e.g. 'scion://agent/<slug>'.")
    ended_at: str = Field(
        default="", description="ISO 8601 timestamp when the run ended; empty while the run is in progress."
    )
    outcome: str = Field(default="in_progress", description="Run outcome: in_progress, success, failure, or aborted.")
    limits_exceeded_reason: str = Field(
        default="",
        description="max_turns or max_duration when the run stopped with limits_exceeded (read from the agent's "
        "[LIMITS_EXCEEDED] log line); empty if not applicable or not recorded.",
    )
    commit_sha: str = Field(
        default="",
        description="Git commit hash of the closeout commit linked to this run; empty until closeout completes.",
    )
    tags: list[str] = Field(
        default_factory=list,
        description="Semantic tags placed at the end, using namespaced forms such as 'system:deskops'.",
    )

    @field_validator("intent_at", "dispatch_confirmed_at", "external_ref", "limits_exceeded_reason", mode="before")
    @classmethod
    def _absent_means_empty(cls, value: object) -> object:
        """RunDocs written before these fields existed read them as empty, not as a validation error."""
        return "" if value is None else value
