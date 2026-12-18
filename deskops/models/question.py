"""``QuestionDoc`` and ``LightDecisionDoc``: a question to a person (HITL) and a light decision (C6).

Both are execution documents: a question ends when it is answered and its task advances; a
decision ends when its task closes (if it is durable, an atom keeps it first).
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field
from sldb.api import StructuredNLDoc

from ._template import template as _template

QUESTION_ID_PATTERN = r"^question-.+-[0-9]+$"
DECISION_ID_PATTERN = r"^decision-.+-[0-9]+$"


class QuestionDoc(StructuredNLDoc):
    """A question an agent leaves for a person, without stopping its work."""

    __references__ = []
    __semantics__ = {"type": ["workflow", "question"], "class": ["execution"], "workspace": ["desk"]}
    __template__ = _template("QuestionDoc")

    id: str = Field(description="Stable identifier: 'question-<task-id>-<n>'.", pattern=QUESTION_ID_PATTERN)
    task: str = Field(description="Id of the task the question belongs to.")
    asked_by: str = Field(description="Who asks (an agent or a person).")
    asked_to: str = Field(default="", description="Whom it is for; empty for whoever answers.")
    created_at: str = Field(description="ISO 8601 timestamp when it was asked.")
    status: Literal["open", "answered"] = Field(default="open", description="open until someone answers it.")
    answered_by: str = Field(default="", description="Who answered; empty while open.")
    answered_at: str = Field(default="", description="ISO 8601 timestamp of the answer; empty while open.")
    title: str = Field(description="The question, shown as the H1 heading.")
    options: list[str] = Field(default_factory=list, description="Suggested answers; empty for a free answer.")
    answer: str = Field(default="", description="The answer; empty while open.")


class LightDecisionDoc(StructuredNLDoc):
    """A small decision that does not go to the spec (a light ADR)."""

    __references__ = []
    __semantics__ = {"type": ["workflow", "decision"], "class": ["execution"], "workspace": ["desk"]}
    __template__ = _template("LightDecisionDoc")

    id: str = Field(description="Stable identifier: 'decision-<task-id>-<n>'.", pattern=DECISION_ID_PATTERN)
    task: str = Field(description="Id of the task the decision belongs to.")
    decided_by: str = Field(description="Who decided.")
    created_at: str = Field(description="ISO 8601 timestamp of the decision.")
    durable: bool = Field(
        default=False, description="True when it outlives its task: an atom keeps it when the task closes."
    )
    title: str = Field(description="The decision, shown as the H1 heading.")
    context: str = Field(default="", description="Why it had to be decided.")
    alternatives: list[str] = Field(default_factory=list, description="The options that were not chosen.")
