"""``ReviewDoc``: a receipt anchored to the reviewed document's contract (``__doc_anchors__``)."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator
from sldb.api import StructuredNLDoc

from ._template import template as _template

REVIEW_ID_PATTERN = (
    r"^review-.+-(preflight|bundle|reproduction|goldens|owner|node|doc"
    r"|evidence-(tests|commit|atom|materialization|document|external))-[0-9]+$"
)
SUBJECT_PATTERN = r"^(doc:(st/[A-Z][A-Za-z0-9_]*/[^\s:@/]+|[A-Z][A-Za-z0-9_]*:[^\s:@]+)(@sha256:[0-9a-f]{64})?)?$"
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
    __semantics__ = {"type": ["workflow", "review"], "class": ["execution"], "workspace": ["desk", "runs"]}
    __template__ = _template("ReviewDoc")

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
        description="Document anchor 'doc:st/<Model>/<id>' (optionally pinned with @sha256:<hash>); "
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
        from ._tags import canonical_tags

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
