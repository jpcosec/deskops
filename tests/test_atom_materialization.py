from __future__ import annotations

import sys
from pathlib import Path

from sldb.runtime.validation import extract_model_data, render_model_markdown

from deskops.core.materializers import build_architecture_doc_payload
from deskops.core.models import AtomDoc

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ATOM_SAMPLE = {
    "title": "Deskops reads through sldb",
    "id": "atom-deskops-reads-through-sldb",
    "five_wh_one_plus": "how",
    "answer": "Deskops extracts model payloads from structured markdown with sldb runtime validation.",
    "tags": ["system:deskops", "system:sldb", "topic:composition"],
    "provenance": "",
    "pointers": [],
}


def test_atom_doc_roundtrips() -> None:
    rendered = render_model_markdown(AtomDoc, ATOM_SAMPLE)
    extracted = extract_model_data(AtomDoc, rendered)

    assert extracted == ATOM_SAMPLE
    assert "## Answer" in rendered
    assert "## Materializes Into" not in rendered


def test_atom_materializer_builds_composed_document_payload() -> None:
    doc_payload = build_architecture_doc_payload(ATOM_SAMPLE)

    assert "Materialized from `atom-deskops-reads-through-sldb`" in doc_payload["body"]
    assert "Question facet: `how`" in doc_payload["body"]
    assert ATOM_SAMPLE["answer"] in doc_payload["body"]
