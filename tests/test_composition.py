from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from deskops.models import BoardDoc, RitualDoc, TaskDoc
from sldb.runtime.validation import extract_model_data
from sldb.runtime.validation import render_model_markdown


def test_board_doc_renders_composed_task_summaries(tmp_path: Path):
    task_path = tmp_path / "task-a.md"
    task_path.write_text(
        render_model_markdown(
            TaskDoc,
            {
                "title": "Improve model editing",
                "id": "task-a",
                "status": "active",
                "current_node": "ritual-testing",
                "history": ["task_activates"],
                "why": "Keep the editing intent explicit.",
                "goal": "Support safer contract editing from the CLI.",
                "scope": "CLI model workflow only.",
                "references": [],
                "depends_on": [],
                "pills": [],
                "files": ["src/sldb/cli/commands/models.py"],
                "implementation_path": "Add draft-first mutations and validate before promotion.",
                "validation": ["targeted pytest"],
                "done_when": "The model edit workflow is safe.",
                "tags": ["system:sldb"],
            },
        ),
        encoding="utf-8",
    )

    rendered = render_model_markdown(
        BoardDoc,
        {
            "title": "Desk Board",
            "id": "board-001",
            "scope": "desk",
            "purpose": "Route active execution.",
            "tasks": [str(task_path)],
            "pills": ["desk/contexts/pill-001-task-closure-commit.md"],
            "rituals": ["desk/rituals/execution.md"],
            "notes": "No additional notes.",
            "tags": ["system:sldb"],
        },
    )

    assert "## Task Details" in rendered
    assert "- Improve model editing [active] - Support safer contract editing from the CLI." in rendered
    assert "desk/contexts/pill-001-task-closure-commit.md" in rendered


def test_task_doc_keeps_machine_metadata_in_frontmatter() -> None:
    payload = {
        "title": "Improve model editing",
        "id": "task-a",
        "status": "active",
        "summary": "",
        "why": "Keep the editing intent explicit.",
        "goal": "Support safer contract editing from the CLI.",
        "scope": "CLI model workflow only.",
        "references": [],
        "depends_on": ["task-root"],
        "pills": ["pill-001"],
        "files": ["src/sldb/cli/commands/models.py"],
        "implementation_path": "Add draft-first mutations and validate before promotion.",
        "validation": ["targeted pytest"],
        "done_when": "The model edit workflow is safe.",
        "current_node": "ritual-testing",
        "history": ["task_activates"],
        "tags": ["system:sldb"],
        "task_type": "",
        "inherits_from": [],
        "inherit_acceptance_context": False,
        "atoms": [],
    }

    rendered = render_model_markdown(TaskDoc, payload)
    extracted = extract_model_data(TaskDoc, rendered)

    assert rendered.startswith("---\nid: task-a\nstatus: active")
    assert "depends_on:\n- task-root" in rendered
    assert "tags:\n- system:sldb" in rendered
    assert "ID: task-a" not in rendered
    assert "## Tags" not in rendered
    assert extracted == payload


def test_ritual_doc_round_trips_prose_steps_containing_colons():
    steps = [
        "1. Run a gate: give one fresh subagent only the TaskDoc.",
        "1. Store the reformulation at `runs/subagents/<run-dir>/preflight.md`.",
    ]

    rendered = render_model_markdown(
        RitualDoc,
        {
            "title": "Promotion ritual",
            "id": "ritual-promotion",
            "purpose": "Promote safe drafts only.",
            "trigger": "A model draft is ready.",
            "preconditions": ["A draft exists."],
            "steps": steps,
            "validation": ["Tracked docs still pass."],
            "failure_modes": ["Promoting an invalid draft."],
            "completion": "The active model has been updated safely.",
            "tags": ["system:sldb"],
        },
    )

    assert "## Step Details" not in rendered
    assert extract_model_data(RitualDoc, rendered)["steps"] == steps
