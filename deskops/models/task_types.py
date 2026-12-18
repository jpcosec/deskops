"""Factory task types: ``TaskDoc`` subclasses fixing ``task_type``; the gates are RuleDoc seeds, not code."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .task import TaskDoc


class TaskCodeDoc(TaskDoc):
    """``task.code``: gated by tests, a commit and an atom|materialization link."""

    task_type: Literal["task.code"] = Field(
        default="task.code", description="Workflow task type; fixed to 'task.code' for this model."
    )


class TaskDocsDoc(TaskDoc):
    """``task.docs``: document-only work gated by a commit and a document."""

    task_type: Literal["task.docs"] = Field(
        default="task.docs", description="Workflow task type; fixed to 'task.docs' for this model."
    )


class TaskDebugDoc(TaskDoc):
    """``task.debug``: gated like ``task.code`` but activated by a reproduction, not a bundle."""

    task_type: Literal["task.debug"] = Field(
        default="task.debug", description="Workflow task type; fixed to 'task.debug' for this model."
    )


class TaskRefactorDoc(TaskCodeDoc):
    """``task.refactor``: a ``task.code`` that additionally requires goldens before and after."""

    task_type: Literal["task.refactor"] = Field(
        default="task.refactor", description="Workflow task type; fixed to 'task.refactor' for this model."
    )


class TaskDecisionDoc(TaskDoc):
    """``task.decision``: gated by an owner receipt, a commit and a document."""

    task_type: Literal["task.decision"] = Field(
        default="task.decision", description="Workflow task type; fixed to 'task.decision' for this model."
    )


class TaskAggregateDoc(TaskDoc):
    """``task.aggregate``: closes when its children do."""

    task_type: Literal["task.aggregate"] = Field(
        default="task.aggregate", description="Workflow task type; fixed to 'task.aggregate' for this model."
    )


class TaskExternalDoc(TaskDoc):
    """``task.external``: external work evidenced by an http(s) URL."""

    task_type: Literal["task.external"] = Field(
        default="task.external", description="Workflow task type; fixed to 'task.external' for this model."
    )


#: Factory task type name -> model class.
TASK_TYPE_MODELS: dict[str, type[TaskDoc]] = {
    "task.code": TaskCodeDoc,
    "task.docs": TaskDocsDoc,
    "task.debug": TaskDebugDoc,
    "task.refactor": TaskRefactorDoc,
    "task.decision": TaskDecisionDoc,
    "task.aggregate": TaskAggregateDoc,
    "task.external": TaskExternalDoc,
}

CLOSEOUT_EVIDENCE_KINDS = ("tests", "commit", "atom", "materialization", "document", "external")


def declared_evidence_list(value: object) -> list[str]:
    """The stored ``closeout_evidence`` as plain strings; the vocabulary is checked by the model."""
    if isinstance(value, list):
        items = [str(item) for item in value]
    elif value in (None, ""):
        items = []
    else:
        items = [str(value)]
    return [item.strip() for item in items if item.strip()]


REQUIRED_TASK_FIELDS = ("title", "goal", "scope")


def validate_task_draft(given: dict[str, Any]) -> str:
    """Complete a creation draft (a drawer draft's goal/scope default to its title) and return
    its registered task type; raises ValueError with the operation's refusal when it cannot."""
    for field in REQUIRED_TASK_FIELDS:
        if not str(given.get(field) or "").strip():
            if field != "title" and given.get("from_drawer"):
                given[field] = str(given.get("title") or "")
                continue
            raise ValueError(f"add task requires a {field}: pass --{field.replace('_', '-')}")
    kind = str(given.get("task_type") or "task.code")
    if kind not in TASK_TYPE_MODELS:
        raise ValueError(
            f"{kind!r} is not a registered task type (registered: {', '.join(sorted(TASK_TYPE_MODELS))})"
        )
    return kind
