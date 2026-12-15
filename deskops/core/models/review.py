"""A review receipt anchored to the contract of the document it reviewed (``ReviewDoc``).

A review is a document, not a fact computed in Python (plan gates-por-tipo, D2): the
``ReviewDoc`` records what was reviewed (``subject``), who ran it and with which engine, the
run evidence under ``runs/``, the input/output hashes, and the verdict written by whoever
operates the desk. ``deskops review`` (GC03) writes the receipt with ``verdict: pending``;
``deskops review dispose`` writes the verdict; ``deskops edit review`` refuses to touch it
because a new review is a new document (DC3).

The subject is a document anchor: ``doc:<Model>:<id>``, pinned by sldb (GO07) with
``@sha256:<contract hash>`` when the receipt is saved through ``save_document_payload``. The
field is declared in ``__doc_anchors__``, not ``__references__``: sldb reads every
``__doc_anchors__`` field as a reference too (the ``^subject`` edge the activation rules walk)
and computes its ``anchor_state`` (``intact``, ``changed``, ``lost``) when it composes the
index. Nothing here fabricates that edge or that state.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator
from sldb.api import StructuredNLDoc

REVIEW_ID_PATTERN = (
    r"^review-.+-(preflight|bundle|reproduction|goldens|owner|node|doc"
    r"|evidence-(tests|commit|atom|materialization|document|external))-[0-9]+$"
)
SUBJECT_PATTERN = r"^(doc:[A-Z][A-Za-z0-9_]*:[^\s:@]+(@sha256:[0-9a-f]{64})?)?$"
SUBJECT_REF_PATTERN = r"^([^\s#]+#node:[A-Za-z0-9_.-]+)?$"
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")

ReviewKind = Literal["preflight", "bundle", "reproduction", "goldens", "owner", "node", "doc", "evidence"]
#: Closeout evidence a kind ``evidence`` receipt records (CC33a): one receipt per verified kind.
EvidenceFact = Literal["", "tests", "commit", "atom", "materialization", "document", "external"]
ReviewVerdict = Literal["pending", "accepted", "rejected", "incomplete"]


class ReviewDoc(StructuredNLDoc):
    """Receipt of one cold review (or another external check) bound to a document contract."""

    #: sldb treats every ``__doc_anchors__`` field as a reference too (GO07) and pins it on
    #: save; no Python here fakes the anchor edge or its state.
    __doc_anchors__ = ["subject"]
    __references__ = []
    __semantics__ = {"type": ["workflow", "review"], "workspace": ["desk", "runs"]}
    __template__ = """---
# review-<task>-<kind>-<n>
id: ⸢rev•id⸥
# preflight | bundle | reproduction | goldens | owner | node | doc | evidence
kind: ⸢rev•kind⸥
# kind evidence only: tests | commit | atom | materialization | document | external
fact: ⸢rev•fact⸥
# kind evidence only: what the producer verified, one item per line
value: ⸢rev•value⸥
# doc:<Model>:<id> or empty for reviews of plan nodes
subject: ⸢rev•subject⸥
# <plan>/dag.yaml#node:<ID>; empty when subject names a document
subject_ref: ⸢rev•subject_ref⸥
# RuntimeProfileDoc name or "human"
engine: ⸢rev•engine⸥
actor: ⸢rev•actor⸥
# Run evidence directory under runs/, relative to the project root
run_dir: ⸢rev•run_dir⸥
input_sha256: ⸢rev•input_sha256⸥
# preflight/bundle: SHA-256 of the input with the TaskDoc replaced by its __contract__ digest
contract_sha256: ⸢rev•contract_sha256⸥
output_sha256: ⸢rev•output_sha256⸥
# pending | accepted | rejected | incomplete
verdict: ⸢rev•verdict⸥
reason: ⸢rev•reason⸥
# ISO 8601 timestamp
created_at: ⸢rev•created_at⸥
# ISO 8601 timestamp, empty while pending
disposed_at: ⸢rev•disposed_at⸥
disposed_by: ⸢rev•disposed_by⸥
# e.g. system:deskops
tags: ⸢rev•tags⸥
---

# ⸢rev•title⸥

## Summary

_Summarize what was reviewed and the evidence this receipt records._

⸢rev•summary⸥

## Disposition

_Record the verdict rationale and who disposed of the review._

⸢rev•disposition⸥
""".strip()

    @model_validator(mode="before")
    @classmethod
    def _absent_evidence_fields_are_empty(cls, data: Any) -> Any:
        """Receipts written before kind ``evidence`` have no ``fact``/``value`` keys, and those
        written before the contract digest have no ``contract_sha256``: empty."""
        if isinstance(data, dict):
            return {
                key: value
                for key, value in data.items()
                if not (value is None and key in ("fact", "value", "contract_sha256"))
            }
        return data

    id: str = Field(
        description="Stable review identifier: 'review-<task-id>-<kind>-<n>'.",
        pattern=REVIEW_ID_PATTERN,
    )
    title: str = Field(description="Short human-readable label for the review.")
    kind: ReviewKind = Field(
        description="Review kind: preflight, bundle, reproduction, goldens, owner, node, doc, or evidence."
    )
    fact: EvidenceFact = Field(
        default="",
        description="Closeout evidence kind a kind 'evidence' receipt records; empty for every other kind.",
    )
    value: str = Field(
        default="",
        description="What the closeout producer verified (kind 'evidence'): sorted items joined by newlines.",
    )
    subject: str = Field(
        default="",
        description="Document anchor 'doc:<Model>:<id>' (optionally pinned with @sha256:<hash>); "
        "empty for reviews of plan nodes.",
        pattern=SUBJECT_PATTERN,
    )
    subject_ref: str = Field(
        default="",
        description="Plan-node reference '<plan>/dag.yaml#node:<ID>'; empty when subject names a document.",
        pattern=SUBJECT_REF_PATTERN,
    )
    engine: str = Field(default="", description="RuntimeProfileDoc name that produced the review, or 'human'.")
    actor: str = Field(default="", description="Identity that ran or disposed of the review (deskops/identity.py).")
    run_dir: str = Field(default="", description="Run evidence directory under runs/, relative to the project root.")
    input_sha256: str = Field(default="", description="SHA-256 of the review input, 64 lowercase hex digits or empty.")
    contract_sha256: str = Field(
        default="",
        description="Preflight/bundle: SHA-256 of the review input with the TaskDoc text replaced by its "
        "__contract__ digest; review status compares it instead of input_sha256. Empty on older receipts.",
    )
    output_sha256: str = Field(
        default="", description="SHA-256 of the review output, 64 lowercase hex digits or empty."
    )
    verdict: ReviewVerdict = Field(
        default="pending", description="Review verdict: pending, accepted, rejected, or incomplete."
    )
    reason: str = Field(default="", description="Why the verdict was reached; required when accepted or rejected.")
    created_at: str = Field(description="ISO 8601 timestamp when the review receipt was created.")
    disposed_at: str = Field(default="", description="ISO 8601 timestamp of the disposition; empty while pending.")
    disposed_by: str = Field(default="", description="Identity that disposed of the review; empty while pending.")
    summary: str = Field(default="", description="What was reviewed and what evidence the receipt records.")
    disposition: str = Field(default="", description="Verdict rationale and who disposed of the review.")
    tags: list[str] = Field(
        default_factory=list,
        description="Semantic tags placed at the end; the model's own tags (workspace.desk.runs, "
        "type.workflow.review) are not repeated here.",
    )

    @field_validator("tags", mode="before")
    @classmethod
    def _one_tag_vocabulary(cls, tags: object) -> object:
        if not isinstance(tags, (list, tuple)):
            return tags
        from deskops.core.tag_vocabulary import canonical_tags

        return canonical_tags(tags, cls)

    @model_validator(mode="after")
    def _validate_review(self) -> ReviewDoc:
        _validate_subject(self)
        _validate_kind_fields(self)
        _validate_verdict_fields(self)
        _validate_sha_fields(self)
        _validate_run_dir(self)
        return self


def _validate_subject(doc: Any) -> None:
    if bool(doc.subject.strip()) == bool(doc.subject_ref.strip()):
        raise ValueError("exactly one of subject or subject_ref must be non-empty")


def _validate_kind_fields(doc: Any) -> None:
    if doc.kind == "evidence" and not doc.fact:
        raise ValueError("kind 'evidence' requires fact")
    if doc.kind != "evidence" and (doc.fact or doc.value):
        raise ValueError("fact and value are only for kind 'evidence'")


def _validate_verdict_fields(doc: Any) -> None:
    if doc.verdict in {"accepted", "rejected"}:
        if not doc.reason.strip():
            raise ValueError(f"verdict {doc.verdict!r} requires a non-empty reason")
        if not doc.disposed_by.strip():
            raise ValueError(f"verdict {doc.verdict!r} requires disposed_by")
    if doc.verdict == "pending" and (doc.disposed_at.strip() or doc.disposed_by.strip()):
        raise ValueError("disposed_at and disposed_by must be empty while verdict is pending")


def _validate_sha_fields(doc: Any) -> None:
    for field_name in ("input_sha256", "contract_sha256", "output_sha256"):
        value = getattr(doc, field_name).strip()
        if value and not SHA256_PATTERN.fullmatch(value):
            raise ValueError(f"{field_name} must be 64 lowercase hex digits or empty")


def _validate_run_dir(doc: Any) -> None:
    if doc.run_dir and doc.run_dir != "runs" and not doc.run_dir.startswith("runs/"):
        raise ValueError("run_dir must be relative to the project root and under runs/")
