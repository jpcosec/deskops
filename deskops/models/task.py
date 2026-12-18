"""``TaskDoc``: a desk task, its lifecycle position and declared closeout evidence."""

from pydantic import Field, field_validator, model_serializer, model_validator

from ._template import template as _template
from .base import OperationalArtifactDoc
from .pointers import check_pointers
from .task_lifecycle import lifecycle_errors

# An absent `optrev` key extracts as None: drop it so the default applies.
_ABSENT_FRONTMATTER_DEFAULTS = frozenset(
    {
        "status",
        "summary",
        "current_node",
        "history",
        "references",
        "depends_on",
        "pills",
        "files",
        "pointers",
        "task_type",
        "inherits_from",
        "inherit_acceptance_context",
        "atoms",
        "from_drawer",
        "phase",
        "closeout_evidence",
        "tags",
    }
)


class TaskDoc(OperationalArtifactDoc):
    __artifact__ = {
        "id_pattern": "task-{slug}",
        "status_default": "draft",
        "tags": [],
    }
    # Contract fields: editing one leaves receipts `changed`; status/tags/references do not.
    __contract__ = ["title", "goal", "scope", "implementation_path", "files", "validation", "done_when"]
    __references__ = ["references", "depends_on", "inherits_from", "current_node", "pills", "atoms"]
    # H6: inheritance from `inherits_from`, composed by sldb as `<field>__effective`.
    __inherits__ = {
        "from": "inherits_from",
        "fields": {
            "references": "union",
            "pills": "union",
            "tags": "union",
            "atoms": "union",
            "validation": {"mode": "union", "when": "inherit_acceptance_context"},
            "done_when": {"mode": "first", "when": "inherit_acceptance_context"},
        },
    }
    # sldb state machine: `current_node` changes only by taking a lifecycle edge (appending to `history`).
    __state_machine__ = {
        "state": "current_node",
        "states": "RitualDoc",
        "history": "history",
        "initial": "ritual-execution",
        "final": "complete",
    }
    __reference_models__ = {
        "depends_on": ["TaskDoc"],
        "inherits_from": ["TaskDoc"],
        "current_node": ["RitualDoc"],
        "pills": ["PillDoc"],
        "atoms": ["AtomDoc"],
    }
    model_config = {"extra": "ignore"}
    __semantics__ = {"type": ["workflow", "task"], "class": ["execution"], "workspace": ["desk"], "board": ["tareas"]}

    __template__ = _template("TaskDoc")

    @model_validator(mode="before")
    @classmethod
    def _apply_absent_frontmatter_defaults(cls, data: dict) -> dict:
        if isinstance(data, dict):
            return {
                key: value for key, value in data.items() if not (value is None and key in _ABSENT_FRONTMATTER_DEFAULTS)
            }
        return data

    title: str = Field(description="Short action-oriented task title.")
    why: str | None = Field(default="Not provided.", description="Rationale or business driver behind the task.")
    id: str = Field(description="Stable task identifier.")
    status: str = Field(description="Current task state, typically active or blocked.")
    goal: str = Field(description="Concrete intended result for the task.")
    scope: str = Field(description="What is in and out of scope for the task.")
    references: list[str] = Field(
        default_factory=list,
        description="Relevant references such as files, docs, commits, or commands.",
    )
    depends_on: list[str] = Field(
        default_factory=list,
        description="Task identifiers that must complete first.",
    )
    pills: list[str] = Field(
        default_factory=list,
        description="Pill identifiers required for safe execution of the task.",
    )
    files: list[str] = Field(
        default_factory=list,
        description="Files or paths expected to change during the task.",
    )
    pointers: list[str] = Field(
        default_factory=list,
        description=(
            "Where this applies, as pointers with a class prefix: 'doc:<Model>:<id>', "
            "'tag:<namespace>:<value>' or 'code:<path>::<qualified_name>'. Optional; the free-text "
            "where/files stay as they are."
        ),
    )

    @field_validator("pointers", mode="before")
    @classmethod
    def _pointers_are_well_formed(cls, value: object) -> object:
        return check_pointers(value)

    implementation_path: str = Field(description="Suggested implementation path for completing the task.")
    validation: list[str] = Field(
        default_factory=list,
        description="Tests, checks, or commands required before closure.",
    )
    done_when: str = Field(description="Observable completion rule for the task.")
    tags: list[str] = Field(
        default_factory=list,
        description="Semantic tags placed at the end, using namespaced forms such as 'system:sldb' or "
        "'language:python'.",
    )
    task_type: str = Field(
        default="",
        description="Workflow task type such as design, implementation, test, reflection, or closeout.",
    )
    inherits_from: list[str] = Field(
        default_factory=list,
        description="Task identifiers that provide inherited workflow context.",
    )
    inherit_acceptance_context: bool = Field(
        default=False,
        description="Whether validation and done-when context should be inherited from referenced tasks.",
    )
    atoms: list[str] = Field(
        default_factory=list,
        description="Workflow or knowledge atoms explicitly bound to the task.",
    )
    from_drawer: str = Field(
        default="",
        description="Repo-relative path of the desk/drawer/ file this task was authored from; empty when it was not.",
    )

    phase: str = Field(
        default="",
        description=(
            "DAG phase id this task belongs to, as declared by the Board; empty when it belongs to none. "
            "Edited with 'deskops edit task'; there is no phase command."
        ),
    )

    closeout_evidence: list[str] = Field(
        default_factory=list,
        description=(
            "Evidence the closeout gate requires, declared when the task is created. "
            "Closed vocabulary: tests, commit, atom, materialization, document, external. "
            "Empty means the task predates the field and is gated as code."
        ),
    )

    @field_validator("closeout_evidence", mode="before")
    @classmethod
    def _closeout_evidence_is_closed_vocabulary(cls, value: object) -> object:
        from .task_types import CLOSEOUT_EVIDENCE_KINDS

        if isinstance(value, (list, tuple)):
            for item in value:
                if item not in CLOSEOUT_EVIDENCE_KINDS:
                    raise ValueError(
                        f"closeout_evidence: {item!r} is not in the closed vocabulary "
                        f"({', '.join(CLOSEOUT_EVIDENCE_KINDS)})"
                    )
        return value

    @field_validator("title")
    @classmethod
    def _title_is_written(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Task title cannot be empty")
        return value

    @model_validator(mode="after")
    def _lifecycle_is_coherent(self) -> "TaskDoc":
        """status, current_node and history form a state the lifecycle graph or closeout can
        produce (``task_lifecycle.lifecycle_errors``); sldb builds the model on every write, so a
        direct ``sldb fields update``/``docs update``/``/save`` cannot leave a task outside it."""
        errors = lifecycle_errors(self.status, self.current_node, list(self.history))
        if errors:
            raise ValueError(f"Task {self.id} lifecycle is inconsistent: " + "; ".join(errors))
        return self

    @model_serializer(mode="wrap")
    def _omit_unset_optional_fields(self, handler):
        """Omit ``from_drawer``/``phase``/``closeout_evidence`` when unset, so re-rendering a
        task that predates them stays byte-identical (the contract hash still covers the fields)."""
        data = handler(self)
        if not data.get("from_drawer"):
            data.pop("from_drawer", None)
        if not data.get("phase"):
            data.pop("phase", None)
        if not data.get("closeout_evidence"):
            data.pop("closeout_evidence", None)
        return data
