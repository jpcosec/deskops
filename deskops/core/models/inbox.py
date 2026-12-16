"""``InboxNoteDoc``: a cross-desk inbox note, always open (ack deletes it)."""

from typing import Literal

from pydantic import Field, field_validator
from sldb.api import StructuredNLDoc


class InboxNoteDoc(StructuredNLDoc):
    # Artifact-level defaults `deskops add` applies (formerly one YAML spec per artifact):
    # the id built from the slug, the status a new document gets, and its default tags.
    __artifact__ = {
        "id_pattern": "inbox-note-{slug}",
        "status_default": "open",
        "tags": [],
    }
    __semantics__ = {
        "type": ["desk", "inbox-note"],
        "workspace": ["desk", "inbox"],
    }
    __template__ = """---
# unclear | suggestion | alert
kind: ⸢rev•kind⸥
# e.g., other_repo
sender_project: ⸢optrev•sender_project⸥
# e.g., target_repo
target_project: ⸢optrev•target_project⸥
# ISO 8601 timestamp
created_at: ⸢rev•created_at⸥
# open: the note is deleted on ack, never closed
status: ⸢rev•status⸥
# project identity that acknowledged the note
acknowledged_by: ⸢optrev•acknowledged_by⸥
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: ⸢optrev•acknowledged_at⸥
# why the note was acknowledged; empty when no reason was given
ack_reason: ⸢optrev•ack_reason⸥
# conversation thread/message the note came from, e.g. #hilo/1234
conversation_ref: ⸢optrev•conversation_ref⸥
---

# ⸢rev•title⸥

_Describe the incoming message with enough evidence to triage._

⸢rev,markdown•body⸥
"""

    kind: Literal["unclear", "suggestion", "alert"] = Field(
        description="Inbox note type: unresolved confusion, an improvement proposal, or a system alert to the desk."
    )
    sender_project: str | None = Field(
        default=None, description="Project that sent the inbox message, resolved from the repo registry when possible."
    )
    target_project: str | None = Field(
        default=None, description="Project the inbox note targets, resolved from the shared desk identity contract."
    )
    created_at: str = Field(description="Timestamp for when the inbox note was created.")
    status: Literal["open"] = Field(
        description="The inbox note is always open: `deskops message ack` deletes it instead of closing it."
    )
    acknowledged_by: str | None = Field(
        default=None, description="Project identity that acknowledged the inbox note."
    )
    acknowledged_at: str | None = Field(
        default=None, description="Timestamp for when the inbox note was acknowledged."
    )
    ack_reason: str = Field(
        default="",
        description="Why the inbox note was acknowledged, recorded by `deskops message ack --reason` in "
        "`desk/retirements.jsonl`; empty when none was given.",
    )

    conversation_ref: str | None = Field(
        default=None,
        description='Optional conversation reference in the form "<thread>/<message id>" or just "<thread>" (e.g. '
        '"#acuerdos-sldb1/1234"); empty is not written.',
    )

    @field_validator("conversation_ref", mode="before")
    @classmethod
    def _blank_conversation_ref_is_absent(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value.strip() if isinstance(value, str) else value

    @field_validator("ack_reason", mode="before")
    @classmethod
    def _absent_ack_reason_is_empty(cls, value: object) -> object:
        # A note written before ack_reason existed has no such key and reads as ''.
        return "" if value is None else value

    title: str = Field(description="Inbox note title shown as the H1 heading.")
    body: str = Field(description="Markdown body describing the question or suggestion in detail.")
