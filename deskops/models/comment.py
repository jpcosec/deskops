"""``CommentDoc``: a comment on a task, anchored to a quote of its text (plannotator's annotation)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field
from sldb.api import StructuredNLDoc

from ._template import template as _template

COMMENT_ID_PATTERN = r"^comment-.+-[0-9]+$"


class CommentDoc(StructuredNLDoc):
    """One comment: who said what about which text of which task, and whether it is settled."""

    __references__ = []
    __semantics__ = {"type": ["workflow", "comment"], "class": ["execution"], "workspace": ["desk"]}
    __template__ = _template("CommentDoc")

    id: str = Field(description="Stable comment identifier: 'comment-<task-id>-<n>'.", pattern=COMMENT_ID_PATTERN)
    task: str = Field(description="Id of the task the comment is about.")
    field: str = Field(
        default="",
        description="Task section the quote comes from (why, goal, scope, ...); empty for the whole task.",
    )
    author: str = Field(description="Who wrote the comment.")
    created_at: str = Field(description="ISO 8601 timestamp when the comment was written.")
    status: Literal["open", "resolved"] = Field(default="open", description="open until someone resolves it.")
    resolved_by: str = Field(default="", description="Who resolved it; empty while open.")
    resolved_at: str = Field(default="", description="ISO 8601 timestamp of the resolution; empty while open.")
    title: str = Field(description="First line of the comment, shown as the H1 heading.")
    quote: str = Field(default="", description="The selected text the comment points at; empty for the whole task.")
    body: str = Field(description="The comment itself, Markdown.")
