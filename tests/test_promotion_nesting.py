from __future__ import annotations

import re
from pathlib import Path

from sldb.api import track_document_file
from sldb.runtime.validation import extract_model_data
from sldb.runtime.validation import render_model_markdown

from deskops.cli.main import main
from deskops.models import TaskDoc
from deskops.operations import DeskopsOperations
from deskops.paths import package_pythonpath


def _section(body: str, heading: str) -> str:
    match = re.search(rf"^## {re.escape(heading)}\s*$\n(.*?)(?=^## |\Z)", body, flags=re.MULTILINE | re.DOTALL)
    assert match is not None, f"missing section {heading}"
    return match.group(1).strip()


def test_inbox_promotion_keeps_structured_sections_flat_in_drawer(tmp_path: Path) -> None:
    assert main(["desk", "install", str(tmp_path)]) == 0

    note = tmp_path / "desk" / "inbox" / "20260902-010101-suggestion-structured-intake.md"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(
        "---\n"
        "kind: suggestion\n"
        "status: open\n"
        "---\n\n"
        "# Structured Intake\n\n"
        "## Goal\n\n"
        "Keep authored goal text.\n\n"
        "## Scope\n\n"
        "Keep authored scope text.\n\n"
        "## Validation\n\n"
        "- pytest tests/test_promotion_nesting.py -q\n\n"
        "## Done When\n\n"
        "Nested sections stay flat after promotion.\n",
        encoding="utf-8",
    )

    assert main(["promote", "inbox-to-drawer-task", "structured-intake", "--root", str(tmp_path)]) == 0

    drawer_task = tmp_path / "desk" / "drawer" / "tasks" / "task-structured-intake.md"
    text = drawer_task.read_text(encoding="utf-8")

    assert text.count("## Goal") == 1
    assert text.count("## Scope") == 1
    assert text.count("## Validation") == 1
    assert text.count("## Done When") == 1
    payload = extract_model_data(TaskDoc, text)
    assert payload["goal"] == "Keep authored goal text."
    assert payload["scope"] == "Keep authored scope text."
    assert payload["validation"] == ["pytest tests/test_promotion_nesting.py -q"]
    assert "## Validation" not in _section(text, "Scope")
    assert "## Done When" not in _section(text, "Scope")


def test_advance_task_keeps_nested_h3_sections_inside_scope(lifecycle_desk: Path) -> None:
    tmp_path = lifecycle_desk
    operations = DeskopsOperations(tmp_path)
    operations.ensure_workspace()

    payload = {
        "id": "task-nested-active",
        "title": "Nested Active",
        "status": "draft",
        "why": "Why.",
        "goal": "Goal text.",
        "scope": (
            "Keep this intro in scope.\n\n"
            "### Implementation Path\n\n"
            "Nested implementation path.\n\n"
            "### Validation\n\n"
            "- pytest tests/test_promotion_nesting.py -q\n\n"
            "### Done When\n\n"
            "Nested done-when text."
        ),
        "implementation_path": "Generated implementation path.",
        "validation": ["pytest"],
        "done_when": "Generated done-when text.",
        "references": [],
        "depends_on": [],
        "pills": [],
        "files": [],
        "tags": ["workspace:desk", "artifact:task"],
        "task_type": "",
        "inherits_from": [],
        "inherit_acceptance_context": False,
        "atoms": [],
        "current_node": "",
        "history": [],
    }
    task_path = tmp_path / "desk" / "tasks" / "task-nested-active.md"
    task_path.write_text(render_model_markdown(TaskDoc, payload) + "\n", encoding="utf-8")
    # Tasks resolve through the store (CC35b a7): track the hand-written task the way
    # `desk update --apply` tracks a desk file (its nested headings are the point of the test).
    track_document_file(
        tmp_path / ".sldb", "TaskDoc", task_path, name="task-nested-active", pythonpath=package_pythonpath(), force=True
    )

    task, result = operations.advance_task("task-nested-active")

    assert result is not None and result.progressed
    assert task is not None
    assert task.scope.startswith("Keep this intro in scope.")
    assert "### Implementation Path" in task.scope
    assert task.implementation_path == "Generated implementation path."
    assert task.validation == ["pytest"]
    assert task.done_when == "Generated done-when text."
