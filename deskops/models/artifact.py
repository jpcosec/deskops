"""``ArtifactDoc``: a generated artifact registered in the desk (JP, decisions 6 and 7, 2026-11-19).

A report, a diagnosis or a proposal that Claude or the desk generates is registered with who
produced it, from what, for whom and when it last ran, so that an artifact nobody reads, or that
never ran, can be found and deleted.
"""

from __future__ import annotations

from pydantic import Field
from sldb.api import StructuredNLDoc

from ._template import template as _template


class ArtifactDoc(StructuredNLDoc):
    """A generated file: who produced it, from what, who reads it and when it last ran."""

    __references__ = []
    __semantics__ = {"type": ["workflow", "artifact"], "class": ["execution"], "workspace": ["desk", "artifacts"]}
    __template__ = _template("ArtifactDoc")

    id: str = Field(pattern=r"^artifact-[a-z0-9][a-z0-9-]*$", description="'artifact-<slug>'.")
    title: str = Field(description="What the artifact is.")
    path: str = Field(min_length=1, description="Repo path of the artifact, or 'repo-<name>:<path>' in another repo.")
    producer: str = Field(min_length=1, description="Who generates it: agent:<id>, human:<id>, or the command.")
    session: str = Field(default="", description="Task, run or assignment it was generated for; empty if none.")
    sources: list[str] = Field(default_factory=list, description="What it is generated from.")
    consumers: list[str] = Field(default_factory=list, description="Who reads it: tasks, repos, views or people.")
    last_run: str = Field(default="", description="ISO 8601 time it was last generated; empty if it never ran.")
    regenerate: str = Field(default="", description="Command that generates it again; empty if none.")
    summary: str = Field(default="", description="What it says or is for.")
