"""The runtime ``Task`` view: a TaskDoc plus its inherited effective context and host/owner tags."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from deskops.core.lifecycle import TransitionResult


def namespace_values(tags: Iterable[str] | None, namespace: str) -> list[str]:
    """The sorted ``<namespace>:<value>`` tag values a task carries."""
    prefix = f"{namespace}:"
    values = set()
    for tag in tags or []:
        text = str(tag)
        if text.startswith(prefix) and text.split(":", 1)[1].strip():
            values.add(text.split(":", 1)[1].strip())
    return sorted(values)


def namespace_of(tags: Iterable[str] | None, namespace: str) -> str | None:
    """The first ``<namespace>:`` tag value of a task, or None when it carries none."""
    values = namespace_values(tags, namespace)
    return values[0] if values else None


def host_values(tags: Iterable[str] | None) -> list[str]:
    """The sorted ``host:<value>`` tag values a task carries (the machine it runs on)."""
    return namespace_values(tags, "host")


def host_of(tags: Iterable[str] | None) -> str | None:
    """The first ``host:`` tag value of a task, or None when it carries none."""
    return namespace_of(tags, "host")


def owner_values(tags: Iterable[str] | None) -> list[str]:
    """The sorted ``owner:<value>`` tag values a task carries (who is responsible for it)."""
    return namespace_values(tags, "owner")


def owner_of(tags: Iterable[str] | None) -> str | None:
    """The first ``owner:`` tag value of a task, or None when it carries none."""
    return namespace_of(tags, "owner")


@dataclass(slots=True)
class Task:
    """A task as deskops reads it: the TaskDoc fields plus inherited (``effective_*``) context.

    Its lifecycle position is ``current_node``, a ritual of the desk's lifecycle graph
    (deskops/lifecycle.py) or ``complete``.
    """

    id: str
    title: str
    status: str
    summary: str
    tags: list[str]
    current_node: str
    history: list[str]
    goal: str
    scope: str
    references: list[str]
    depends_on: list[str]
    pills: list[str]
    files: list[str]
    implementation_path: str
    validation: list[str]
    done_when: str
    task_type: str = ""
    inherits_from: list[str] = field(default_factory=list)
    inherit_acceptance_context: bool = False
    atoms: list[str] = field(default_factory=list)
    from_drawer: str = ""
    pointers: list[str] = field(default_factory=list)
    closeout_evidence: list[str] = field(default_factory=list)
    effective_references: list[str] = field(default_factory=list)
    effective_pills: list[str] = field(default_factory=list)
    effective_tags: list[str] = field(default_factory=list)
    effective_atoms: list[str] = field(default_factory=list)
    effective_validation: list[str] = field(default_factory=list)
    effective_done_when: str = ""

    @property
    def host(self) -> str | None:
        """The machine this task runs on, from its ``host:`` tag (inherited tags included)."""
        return host_of(self.effective_tags or self.tags)

    @property
    def owner(self) -> str | None:
        """Who is responsible for this task, from its ``owner:`` tag (inherited tags included)."""
        return owner_of(self.effective_tags or self.tags)


__all__ = [
    "Task",
    "TransitionResult",
    "host_of",
    "host_values",
    "namespace_of",
    "namespace_values",
    "owner_of",
    "owner_values",
]
