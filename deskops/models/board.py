"""``BoardDoc``: the board's own definition (phases, pills, rituals); its tasks are computed."""

from pydantic import BaseModel, Field, field_validator, model_validator

from ._template import template as _template
from .base import OperationalArtifactDoc


class PhaseIntegration(BaseModel):
    validation: list[str] = Field(
        default_factory=list,
        description="Combined validation commands run once the phase tasks are done.",
    )
    closing_commit: str | None = Field(
        default=None,
        description="Phase closing commit that integrates the phase.",
    )


class Phase(BaseModel):
    id: str = Field(description="Stable phase identifier.")
    tasks: list[str] = Field(default_factory=list, description="Task references forming this phase.")
    integration: PhaseIntegration = Field(
        default_factory=PhaseIntegration,
        description="Phase integration: combined validation and closing commit.",
    )


class BoardDoc(OperationalArtifactDoc):
    __artifact__ = {
        "id_pattern": "board-{slug}",
        "status_default": "active",
        "tags": [],
    }
    __containment__ = {"tasks": ["TaskDoc"], "pills": ["PillDoc"], "rituals": ["RitualDoc"]}
    __semantics__ = {"type": ["workflow", "board"], "class": ["generated"], "workspace": ["desk"]}
    __compositions__ = {
        "task_summaries": {
            "source_field": "tasks",
            "model": "deskops.models:TaskDoc",
            "template": "- {title} [{status}] - {goal}",
        }
    }
    __template__ = _template("BoardDoc")

    title: str = Field(description="Board title for one active routing surface.")
    id: str = Field(description="Stable board identifier.")
    scope: str = Field(description="What area or workspace this board routes.")
    purpose: str = Field(description="Why this board exists and what it indexes.")
    tasks: list[str] = Field(
        default_factory=list,
        description=(
            "Legacy task references; no longer maintained. The routed tasks are computed from the "
            "TaskDocs under desk/tasks/ (doc_access.board_task_refs); a stale entry here is ignored "
            "and an unlisted task file still routes."
        ),
    )
    pills: list[str] = Field(
        default_factory=list,
        description="Active pill document references routed by this board.",
    )
    rituals: list[str] = Field(
        default_factory=list,
        description="Ritual document references relevant to this board.",
    )
    phases: list[Phase] = Field(
        default_factory=list,
        description=(
            "DAG phase definitions: id and integration. A task names its phase in its own `phase` "
            "field; `Phase.tasks` is still read for boards declared before that field existed."
        ),
    )
    notes: str = Field(
        default="No additional notes.",
        description="Short operational notes about the current routed set.",
    )
    tags: list[str] = Field(
        default_factory=list,
        description="Semantic tags placed at the end, using namespaced forms such as 'system:sldb'.",
    )

    @field_validator("phases", mode="before")
    @classmethod
    def _absent_phases_are_empty(cls, value):
        return [] if value is None else value

    @model_validator(mode="after")
    def _task_in_one_phase(self):
        seen: set[str] = set()
        for phase in self.phases:
            for task in phase.tasks:
                if task in seen:
                    raise ValueError(f"task {task!r} appears more than once in the board phases")
                seen.add(task)
        return self
