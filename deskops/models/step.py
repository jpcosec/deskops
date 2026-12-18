"""``StepDoc``: one named step with its action and expected outcome."""

from pydantic import Field
from sldb.api import StructuredNLDoc

from ._template import template as _template


class StepDoc(StructuredNLDoc):
    __artifact__ = {
        "id_pattern": "step-{slug}",
        "status_default": "active",
        "tags": [],
    }
    __semantics__ = {"type": ["workflow", "step"], "class": ["declaration"], "workspace": ["desk"]}
    __template__ = _template("StepDoc")

    title: str = Field(description="Short step title.")
    id: str = Field(description="Stable step identifier.")
    action: str = Field(description="What the step should do.")
    outcome: str = Field(description="What the step should produce or confirm.")
    tags: list[str] = Field(
        default_factory=list,
        description="Semantic tags placed at the end, using namespaced forms such as 'topic:testing'.",
    )
