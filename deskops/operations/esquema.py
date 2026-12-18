"""C8: the schema of a task type, for a UI that does not know the type in advance.

A declared type (C4b) may add fields on top of TaskDoc, like a task.ui with ``screen``. The UI
asks for them here and shows and edits them generically; it never names a type.
"""

from __future__ import annotations

from typing import Any

from .. import models
from ..documents import address, read, resolve, task_models
from .interface import OperationError, _operation


def _own_fields(cls: Any) -> list[str]:
    """The fields ``cls`` adds on top of TaskDoc, in declaration order (task_type is the type itself)."""
    base = set(models.TaskDoc.model_fields)
    return [name for name in cls.model_fields if name not in base and name != "task_type"]


def _describe(cls: Any, name: str) -> dict[str, Any]:
    prop = cls.model_json_schema().get("properties", {}).get(name, {})
    info = cls.model_fields[name]
    default = info.get_default(call_default_factory=True)
    return {
        "name": name,
        "type": prop.get("type", "string"),
        "description": info.description or "",
        "enum": prop.get("enum") or [],
        "default": default if isinstance(default, str | int | float | bool | list | type(None)) else str(default),
    }


@_operation(writes=False, cli=("schema",))
def schema(task_type: str = "", *, task: str = "", root: str = ".") -> dict[str, Any]:
    """The fields a task type adds on top of TaskDoc (name, type, description, enum, default).

    With ``task`` the type is that task's and each field carries its current ``value``.
    """
    values: dict[str, Any] = {}
    if task:
        row = resolve(root, task)
        values = read(root, address(row["model"], row["name"]))
        task_type = str(values.get("task_type") or task_type)
    kinds = task_models(root)
    if task_type not in kinds:
        raise OperationError(f"{task_type!r} is not a task type here (types: {', '.join(sorted(kinds))})")
    cls = kinds[task_type]
    fields = [_describe(cls, name) for name in _own_fields(cls)]
    if task:
        for field in fields:
            field["value"] = values.get(field["name"], field["default"])
    return {"task_type": task_type, "model": cls.__name__, "fields": fields}
