"""``PillDoc``: a reusable atomic truth (guardrail/context) bound to tasks by when/where/how_not."""

from typing import Literal

from pydantic import Field, field_validator

from ._template import template as _template
from .base import OperationalArtifactDoc
from .pointers import check_pointers


class PillDoc(OperationalArtifactDoc):
    __artifact__ = {
        "id_pattern": "pill-{slug}",
        "status_default": "active",
        "tags": [],
    }
    __semantics__ = {"type": ["workflow", "pill"], "class": ["execution"], "workspace": ["desk"]}
    __template__ = _template("PillDoc")

    title: str = Field(description="Pill title, including semantic prefix when useful, such as 'ADR:' or 'Pattern:'.")
    id: str = Field(description="Stable pill identifier.")
    status: str | None = Field(default=None, description="Pill lifecycle status.")
    summary: str | None = Field(default=None, description="Short semantic summary for the pill.")
    current_node: str | None = Field(default=None, description="Current node in the operational routine.")
    history: list[str] | None = Field(default=None, description="Operational transition history.")
    what: str = Field(description="What the pill defines or clarifies.")
    why: str = Field(description="Why this context matters for implementation or refactoring.")
    when: str = Field(description="When this pill should be applied.")
    where: str = Field(
        description="Where this pill applies, either as general scope or as references to existing code or docs."
    )
    how: str = Field(description="How to apply the guidance in practice.")
    how_not: str = Field(description="How not to apply the guidance or what to avoid.")
    tags: list[str] = Field(
        default_factory=list,
        description="Semantic tags placed at the end, using namespaced forms such as 'language:python' or "
        "'library:pydantic'.",
    )

    pointers: list[str] = Field(
        default_factory=list,
        description=(
            "Where this applies, as pointers with a class prefix: 'doc:<Model>:<id>', "
            "'tag:<namespace>:<value>' or 'code:<path>::<qualified_name>'. Optional; the free-text "
            "where/files stay as they are."
        ),
    )

    work: str | None = Field(
        default=None,
        description="The work this pill belongs to: a task id (task-...) or a drawer plan path under "
        "desk/drawer/plans/. Required for new pills; older pills may lack it.",
    )
    exit: Literal["code", "atom", "delete"] | None = Field(
        default=None,
        description="How the pill ends when its work closes: it flows into code, into an atom, or is deleted.",
    )

    @field_validator("pointers", mode="before")
    @classmethod
    def _pointers_are_well_formed(cls, value: object) -> object:
        return check_pointers(value)
