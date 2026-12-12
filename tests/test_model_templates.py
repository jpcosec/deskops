from __future__ import annotations

import pytest

from deskops.models import AtomDoc
from deskops.models import BoardDoc
from deskops.models import DeskFAQDoc
from deskops.models import InboxNoteDoc
from deskops.models import PillDoc
from deskops.models import RepositoryDoc
from deskops.models import RitualDoc
from deskops.models import RunDoc
from deskops.models import RuntimeProfileDoc
from deskops.models import StepDoc
from deskops.models import TaskDoc
from sldb.runtime.validation import extract_model_data
from sldb.runtime.validation import render_model_markdown
from sldb.runtime.validation import validate_model_input_roundtrip


MODEL_PAYLOADS = [
    (
        AtomDoc,
        {
            "id": "atom-template-test",
            "title": "Template Test",
            "five_wh_one_plus": "what",
            "answer": "A template test proves instructions stay fixed.",
            "tags": ["system:deskops"],
        },
    ),
    (
        BoardDoc,
        {
            "id": "board-template-test",
            "title": "Template Board",
            "scope": "desk",
            "purpose": "Route template validation.",
            "tasks": [],
            "pills": ["desk/contexts/pill-template.md"],
            "rituals": ["desk/rituals/testing.md"],
            "notes": "No extra notes.",
            "tags": ["workspace:desk"],
        },
    ),
    (
        DeskFAQDoc,
        {
            "title": "Template FAQ",
            "body": "How does it work?\n\nIt roundtrips fixed text safely.",
        },
    ),
    (
        InboxNoteDoc,
        {
            "kind": "suggestion",
            "sender_project": "test-project",
            "target_project": "target-project",
            "created_at": "2026-06-13T00:00:00",
            "status": "open",
            "acknowledged_by": None,
            "acknowledged_at": None,
            "title": "Template Inbox Note",
            "body": "Capture enough evidence to triage this note.",
        },
    ),
    (
        PillDoc,
        {
            "id": "pill-template-test",
            "title": "Template Pill",
            "what": "A context capsule.",
            "why": "It prevents ambiguity.",
            "when": "Before editing templates.",
            "where": "deskops/models.",
            "how": "Follow fixed text rules.",
            "how_not": "Do not put comments in frontmatter.",
            "tags": ["topic:templates"],
        },
    ),
    (
        RepositoryDoc,
        {
            "id": "repo-template-test",
            "name": "template-repo",
            "path": ".",
            "status": "active",
            "description": "Repository used to validate template roundtrips.",
            "tags": ["type:tool"],
        },
    ),
    (
        RitualDoc,
        {
            "id": "ritual-template-test",
            "title": "Template Ritual",
            "purpose": "Validate fixed instructions.",
            "trigger": "A template changes.",
            "preconditions": ["A model exists."],
            "steps": [],
            "validation": ["Roundtrip passes."],
            "failure_modes": ["Instruction text is extracted as data."],
            "completion": "All templates roundtrip.",
            "tags": ["topic:templates"],
        },
    ),
    (
        StepDoc,
        {
            "id": "step-template-test",
            "title": "Template Step",
            "action": "Render the document.",
            "outcome": "Markdown with fixed instructions.",
            "tags": ["topic:templates"],
        },
    ),
    (
        TaskDoc,
        {
            "id": "task-template-test",
            "title": "Template Task",
            "status": "active",
            "why": "It captures task intent.",
            "goal": "Render helpful task docs.",
            "scope": "Task template only.",
            "references": [],
            "depends_on": [],
            "pills": ["pill-template-test"],
            "files": ["deskops/models/task.py"],
            "current_node": "ritual-testing",
            "history": ["task_activates"],
            "implementation_path": "Edit the task template.",
            "validation": ["pytest tests/test_model_templates.py"],
            "done_when": "The task template roundtrips.",
            "tags": ["topic:templates"],
            "task_type": "test",
            "inherits_from": ["task-parent-template"],
            "inherit_acceptance_context": True,
            "atoms": ["desk/atoms/atom-deskops.md"],
        },
    ),
    (
        RuntimeProfileDoc,
        {
            "id": "runtime-template-test",
            "title": "Template Runtime",
            "status": "active",
            "kind": "pi",
            "binary": "pi",
            "model_flag": "--model",
            "fallback_models_flag": "",
            "fallback_models_join": "comma",
            "tools_flag": "--tools",
            "tools_join": "comma",
            "system_prompt_flag": "--append-system-prompt",
            "system_prompt_delivery": "inline",
            "session_flag": "--session",
            "extra_args": [],
            "unsupported_role_fields": ["fallback_models"],
            "tags": ["system:deskops"],
            "summary": "Template runtime profile for round-trip validation.",
            "notes": "No special requirements.",
        },
    ),
    (
        RunDoc,
        {
            "id": "run-template-test",
            "title": "Template Run",
            "summary": "Template run for round-trip validation.",
            "task_id": "task-template-test",
            "role_id": "role-deskops-executor",
            "kind": "pi",
            "run_dir": "runs/subagents/20260101-template",
            "herdr_pane_id": "w1:p1",
            "session_path": "runs/subagents/20260101-template/session.jsonl",
            "session_sha256": "0" * 64,
            "started_at": "2026-01-01T00:00:00Z",
            "ended_at": "2026-01-01T00:05:00Z",
            "outcome": "success",
            "commit_sha": "deadbeef",
            "tags": ["system:deskops"],
        },
    ),
]


@pytest.mark.parametrize(("model", "payload"), MODEL_PAYLOADS)
def test_model_templates_roundtrip_with_instructional_text(model, payload) -> None:
    expected = model(**payload).model_dump()
    rendered = render_model_markdown(model, payload)
    extracted = extract_model_data(model, rendered)

    # Optional fields left unset leave no trace in the render, so they come back
    # absent from the extraction; the model applies their defaults.
    assert model(**extracted).model_dump() == expected
    assert "_." not in rendered
    assert "_" in rendered
    assert (
        "Describe" in rendered
        or "List" in rendered
        or "Answer" in rendered
        or "Generated" in rendered
        or "Write" in rendered
        or "Summarize" in rendered
    )
    for value in extracted.values():
        if isinstance(value, str):
            assert "_Describe" not in value
            assert "_List" not in value
            assert "_Summarize" not in value


def test_inbox_note_model_remains_backward_compatible_without_new_optional_fields() -> None:
    legacy_note = """---
kind: suggestion
sender_project: legacy-project
created_at: 2026-06-13T00:00:00
status: open
---

# Legacy Inbox Note

This note predates target and ack metadata.
"""

    valid, details = validate_model_input_roundtrip(InboxNoteDoc, legacy_note)
    extracted = extract_model_data(InboxNoteDoc, legacy_note)

    note = InboxNoteDoc(**extracted)

    assert valid, details
    assert note.sender_project == "legacy-project"
    assert note.target_project is None
    assert note.acknowledged_by is None
    assert note.acknowledged_at is None


def test_taskdoc_without_tags_key_validates() -> None:
    # Tasks written before the f6 TaskDoc contract have no `tags:` frontmatter key.
    legacy_task = """---
id: '001'
status: resolved
---

# Define graph UI data contract

## Rationale

_Explain why this task exists or the business driver behind it._

Legacy.

## Goal

_Describe the concrete result this task must produce._

A contract.

## Scope

_State what is in scope and what is out of scope._

Contract only.

## Implementation Path

_Outline the expected implementation route or affected surface._

Write it.

## Validation

_List the checks required before this task can close._

- pytest

## Done When

_Name the observable condition that makes the task complete._

It exists."""

    valid, details = validate_model_input_roundtrip(TaskDoc, legacy_task)
    task = TaskDoc(**extract_model_data(TaskDoc, legacy_task))

    assert valid, details
    assert task.tags == []


def test_pilldoc_lifecycle_roundtrip():
    doc = PillDoc(
        id="pill-abc",
        title="Test Pill",
        what="W",
        why="Y",
        when="W",
        where="W",
        how="H",
        how_not="HN",
        tags=["system:test"],
        status="active",
        summary="sum",
        current_node="cur",
        history=["a", "b"],
    )
    from sldb.runtime.validation import render_model_markdown
    from sldb.runtime.validation import Validator

    rendered = render_model_markdown(PillDoc, doc.render_payload())
    parsed = Validator(PillDoc).extract(rendered)
    assert parsed["id"] == "pill-abc"
    assert parsed["status"] == "active"
    assert parsed["summary"] == "sum"
    assert parsed["current_node"] == "cur"
    assert parsed["history"] == ["a", "b"]
    assert parsed["tags"] == ["system:test"]
