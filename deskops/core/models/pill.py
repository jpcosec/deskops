"""``PillDoc``: a reusable atomic truth (guardrail/context) bound to tasks by when/where/how_not."""

from pydantic import Field, field_validator

from .base import OperationalArtifactDoc
from .pointers import check_pointers


class PillDoc(OperationalArtifactDoc):
    # Artifact-level defaults `deskops add` applies (formerly one YAML spec per artifact):
    # the id built from the slug, the status a new document gets, and its default tags.
    __artifact__ = {
        "id_pattern": "pill-{slug}",
        "status_default": "active",
        "tags": [],
    }
    __semantics__ = {"type": ["workflow", "pill"], "workspace": ["desk"]}
    __template__ = """---
# pill-xxx
id: ⸢rev•id⸥
status: ⸢optrev•status⸥
summary: ⸢optrev•summary⸥
current_node: ⸢optrev•current_node⸥
history: ⸢optrev,list•history⸥
# e.g., language:python, library:pydantic
tags: ⸢rev•tags⸥
pointers: ⸢optrev,list•pointers⸥
---

# ⸢rev•title⸥

## What

_Define the context or guardrail this pill carries._

⸢rev•what⸥

## Why

_Explain why this context matters for safe execution._

⸢rev•why⸥

## When

_Describe when an agent should apply this pill._

⸢rev•when⸥

## Where

_Name the files, surfaces, or scope this pill applies to._

⸢rev•where⸥

## How

_Describe the correct way to apply this guidance._

⸢rev•how⸥

## How Not

_Describe the shortcut or failure mode to avoid._

⸢rev•how_not⸥

""".strip()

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

    @field_validator("pointers", mode="before")
    @classmethod
    def _pointers_are_well_formed(cls, value: object) -> object:
        return check_pointers(value)
