"""``atom.adr``: an accepted ADR is an ``AtomDoc`` that answers *why*, guarded by the ``rule-adr-*`` seeds."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from ._template import template as _template
from .atom import AtomDoc, AtomQuestion, check_slug_id

ADR_TYPE = "atom.adr"
ADR_STATUSES = ("accepted", "superseded")


class AtomAdrDoc(AtomDoc):
    """``atom.adr``: the decision as the answer to *why*, with context, consequences and what it replaces."""

    __artifact__ = {
        "id_pattern": "atom-{slug}",
        "status_default": "accepted",
        "tags": ["system:deskops", "topic:atoms"],
    }
    # Status/supersedes edits are later decisions' effects: the contract is the decision itself.
    __contract__ = ["title", "answer", "context", "consequences", "decided_on", "decided_by"]
    __references__ = ["supersedes", "partial_supersedes"]
    __reference_models__ = {"supersedes": ["AtomAdrDoc"], "partial_supersedes": ["AtomAdrDoc"]}
    __template__ = _template("AtomAdrDoc")

    atom_type: Literal["atom.adr"] = Field(
        default="atom.adr",
        description="Atom type; fixed to 'atom.adr' for this model.",
    )
    status: Literal["accepted", "superseded"] = Field(
        default="accepted",
        description="'accepted' while in force; 'superseded' once an accepted ADR replaces it in full.",
    )
    five_wh_one_plus: AtomQuestion = Field(
        default=AtomQuestion.WHY,
        description="An ADR answers why; the decision is the answer.",
    )
    decided_on: str = Field(description="Date of the decision, YYYY-MM-DD.", pattern=r"^\d{4}-\d{2}-\d{2}$")
    decided_by: str = Field(description="Who made the decision (the owner who disposes the receipt).")
    context: str = Field(description="The forces and the situation that made the decision necessary.")
    consequences: str = Field(description="What the decision makes easier, harder or impossible.")
    alternatives: str | None = Field(default=None, description="Optional: what was considered and discarded.")
    supersedes: list[str] = Field(
        default_factory=list,
        description="Ids of the ADRs this one replaces in full; each becomes 'superseded'.",
    )
    partial_supersedes: list[str] = Field(
        default_factory=list,
        description="Ids of the ADRs this one replaces only in a section; each stays 'accepted'.",
    )
    superseded_section: str | None = Field(
        default=None,
        description="With partial_supersedes: the section of the earlier ADR this one replaces.",
    )
    references: list[str] = Field(
        default_factory=list,
        description="What the decision applies to: files, documents, repositories or tasks.",
    )

    @field_validator("answer", "context", "consequences", mode="before")
    @classmethod
    def _text_not_blank(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            raise ValueError("an ADR section cannot be blank")
        return value

    @field_validator("supersedes", "partial_supersedes", mode="before")
    @classmethod
    def _replaced_ids_are_atoms(cls, value: object) -> object:
        if isinstance(value, list):
            for item in value:
                check_slug_id(item, "atom-", "atom")
        return value


#: Atom type name -> model class, as ``TASK_TYPE_MODELS`` is for tasks. ``AtomDoc`` itself is
#: the untyped atom and is not listed.
ATOM_TYPE_MODELS: dict[str, type[AtomDoc]] = {
    ADR_TYPE: AtomAdrDoc,
}
