"""``deskops drawer promote`` handler: turn a drawer entry into a task document."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from sldb.api import strip_frontmatter
from sldb.api.edges.project_graph.frontmatter_mapping import frontmatter_mapping

from deskops.core.models import TaskDoc
from deskops.operations import DrawerService, template_placeholders

_TASK_SECTION_FIELDS: tuple[tuple[str, str], ...] = (
    ("why", "Rationale"),
    ("goal", "Goal"),
    ("scope", "Scope"),
    ("implementation_path", "Implementation Path"),
    ("validation", "Validation"),
    ("done_when", "Done When"),
)

_TASK_HEADING_TO_FIELD = {heading.lower(): field for field, heading in _TASK_SECTION_FIELDS}


def _task_section_placeholder(heading: str) -> str | None:
    """The TaskDoc template's placeholder paragraph under ``heading``: the same source that
    ``deskops edit`` normalizes with, never a list kept by hand."""
    field = _TASK_HEADING_TO_FIELD.get(heading.lower())
    return template_placeholders(TaskDoc).get(field) if field else None


def _strip_markdown_frontmatter(text: str) -> str:
    if frontmatter_mapping(text) is None:
        return text
    return strip_frontmatter(text)


def _strip_section_placeholder(content: str, heading: str) -> str:
    """Drop the template placeholder paragraph (and blank edges) from a section's content."""
    placeholder = _task_section_placeholder(heading)
    if not placeholder:
        return content
    content_lines = content.splitlines()
    while content_lines and not content_lines[0].strip():
        content_lines.pop(0)
    if content_lines and content_lines[0].strip() == placeholder:
        content_lines.pop(0)
        while content_lines and not content_lines[0].strip():
            content_lines.pop(0)
    return "\n".join(content_lines).strip()


def _store_section(sections: dict[str, str], heading: str | None, buffer: list[str]) -> str | None:
    """Record the buffered lines under ``heading`` (first occurrence wins); return the next heading."""
    if heading is None:
        return None
    field = _TASK_HEADING_TO_FIELD[heading.lower()]
    if field not in sections:
        content = "\n".join(buffer).strip()
        sections[field] = _strip_section_placeholder(content, heading)
    return None


def _parse_task_sections(text: str) -> dict[str, Any]:
    """Read task-shaped headings from a free-form inbox note.

    Inbox notes are not TaskDocs: they have no frontmatter contract and no
    model that can extract them. This private helper only recovers sections
    that happen to look like a task so the drawer candidate preserves them.
    TaskDoc reads never use it; they go through sldb's extractor.
    """
    body = _strip_markdown_frontmatter(text)
    lines = body.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]

    preamble: list[str] = []
    sections: dict[str, str] = {}
    active_heading: str | None = None
    buffer: list[str] = []

    for line in lines:
        match = re.match(r"^##\s+(.+?)\s*$", line)
        heading = match.group(1).strip() if match else None
        if heading is not None and heading.lower() in _TASK_HEADING_TO_FIELD:
            _store_section(sections, active_heading, buffer)
            buffer = []
            active_heading = heading
            continue
        (preamble if active_heading is None else buffer).append(line)
    _store_section(sections, active_heading, buffer)

    return {
        "fields": sections,
        "preamble": "\n".join(preamble).strip(),
        "has_task_sections": bool(sections),
    }


class PromoteCLI:
    """Promote inbox notes into loose drawer candidates.

    There is deliberately no drawer -> active task promotion. The drawer holds
    disorganized, loosely shaped material; an active task is a fully authored
    TaskDoc routed on the board and walked through the desk's lifecycle graph.
    Converting one into the other mechanically meant filling every required
    field with generic placeholders, producing a task that looked structured
    but was not. A drawer item becomes active work only when someone authors
    the task explicitly with `deskops add task`.
    """

    def run(self, args: Any) -> int:
        root = Path(args.root).resolve()
        if args.promote_command == "inbox-to-drawer-task":
            result = DrawerService(root).promote_inbox_to_drawer_task(
                args.selector,
                args.title,
                parse_sections=_parse_task_sections,
            )
            for message in result.messages:
                print(message)
            return result.exit_code
        return 1
