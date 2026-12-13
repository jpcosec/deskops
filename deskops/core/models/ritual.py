"""``RitualDoc``: one lifecycle ritual, its steps and what ``deskops next`` prints there."""

from pydantic import Field

from .base import OperationalArtifactDoc


class RitualDoc(OperationalArtifactDoc):
    # Artifact-level defaults `deskops add` applies (formerly one YAML spec per artifact):
    # the id built from the slug, the status a new document gets, and its default tags.
    __artifact__ = {
        "id_pattern": "ritual-{slug}",
        "status_default": "active",
        "tags": [],
    }
    __semantics__ = {"type": ["workflow", "ritual"], "workspace": ["desk"]}
    __template__ = """---
# ritual-xxx
id: ⸢rev•id⸥
# Ordered prose steps; not document references
steps: ⸢rev•steps⸥
# What `deskops next` prints at this ritual; empty falls back to `steps`
next_actions: ⸢rev•next_actions⸥
# What must hold for a task to leave this ritual; empty falls back to `completion`
advance_when: ⸢rev•advance_when⸥
# e.g., layer:workflow, system:sldb
tags: ⸢rev•tags⸥
---

# ⸢rev•title⸥

## Purpose

_Explain why this ritual exists._

⸢rev•purpose⸥

## Trigger

_State when this ritual should start._

⸢rev•trigger⸥

## Preconditions

_List the conditions that must hold before running the ritual._

- ⸢rev,list•preconditions⸥

## Validation

_List the checks that prove the ritual was performed correctly._

- ⸢rev,list•validation⸥

## Failure Modes

_List common mistakes this ritual prevents._

- ⸢rev,list•failure_modes⸥

## Completion

_Describe what completion looks like._

⸢rev•completion⸥

""".strip()

    title: str = Field(description="Short ritual title.")
    id: str = Field(description="Stable ritual identifier.")
    purpose: str = Field(description="Why the ritual exists.")
    trigger: str = Field(description="When the ritual should be started.")
    preconditions: list[str] = Field(
        default_factory=list,
        description="Conditions that must hold before running the ritual.",
    )
    steps: list[str] = Field(
        default_factory=list,
        description="Ordered prose steps to execute as part of the ritual; not document references.",
    )
    next_actions: list[str] = Field(
        default_factory=list,
        description="What `deskops next` prints as the next actions at this ritual; "
        "when empty, `next` prints the ritual's steps instead.",
    )
    advance_when: list[str] = Field(
        default_factory=list,
        description="What must hold for a task to leave this ritual by `deskops advance`; "
        "when empty, `next` prints the ritual's completion instead.",
    )
    validation: list[str] = Field(
        default_factory=list,
        description="Checks that confirm the ritual was performed correctly.",
    )
    failure_modes: list[str] = Field(
        default_factory=list,
        description="Common mistakes, drifts, or anti-patterns to avoid.",
    )
    completion: str = Field(description="What indicates that the ritual has been completed.")
    tags: list[str] = Field(
        default_factory=list,
        description="Semantic tags placed at the end, using namespaced forms such as 'layer:workflow' or "
        "'system:sldb'.",
    )
