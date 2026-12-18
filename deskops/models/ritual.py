"""``RitualDoc``: one lifecycle ritual, its steps and what ``deskops next`` prints there."""

from pydantic import Field

from ._template import template as _template
from .base import OperationalArtifactDoc


class RitualDoc(OperationalArtifactDoc):
    __artifact__ = {
        "id_pattern": "ritual-{slug}",
        "status_default": "active",
        "tags": [],
    }
    __semantics__ = {"type": ["workflow", "ritual"], "class": ["declaration"], "workspace": ["desk"]}
    __template__ = _template("RitualDoc")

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
