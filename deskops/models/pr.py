"""``PRDoc``: the document every PR carries in ``desk/PRS/pr-<N>.md`` (JP, 2026-11-19).

What, how it was tested and what is left, without the full ritual. Its fields are MEPU's local
model, which this one replaces: MEPU's documents validate unchanged and the model is inherited.
"""

from __future__ import annotations

from pydantic import Field
from sldb.api import StructuredNLDoc

from ._template import template as _template


class PRDoc(StructuredNLDoc):
    """Which work a PR carries, what changes, how it was tested and what is left."""

    __references__ = []
    __semantics__ = {"type": ["workflow", "pr"], "class": ["execution"], "workspace": ["desk", "prs"]}
    __template__ = _template("PRDoc")

    id: str = Field(pattern=r"^pr-\d+$", description="'pr-<PR number>'.")
    title: str = Field(description="PR title.")
    pr: int = Field(description="PR number on the forge.")
    branch: str = Field(description="PR branch.")
    origin: list[str] = Field(min_length=1, description="Task it closes or advances, or the inbox note it comes from.")
    ci_commit: str = Field(default="", description="Commit the CI certified; empty if it did not run.")
    ci_seconds: int = Field(default=0, description="Seconds until green per the CI certificate.")
    ci_tests: int = Field(default=0, description="Tests the CI run selected.")
    change: str = Field(description="What changes and why.")
    testing: str = Field(description="How it was tested.")
    pending: str = Field(description="What is left; 'Nada' if nothing.")
