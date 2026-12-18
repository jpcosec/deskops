"""``pointers``: ``doc:<Model>:<id>``, ``tag:<ns>:<value>`` or ``code:<path>::<name>`` addresses.
deskops only checks the shape; resolving a pointer is sldb's job.
"""

from __future__ import annotations

import re

POINTER_CLASSES = ("doc", "tag", "code")

_DOC = re.compile(r"^(st/[A-Za-z][A-Za-z0-9_]*/[^\s/][^\s]*|[A-Za-z][A-Za-z0-9_]*:[^\s:][^\s]*)$")
_TAG = re.compile(r"^[a-z][a-z0-9_-]*(:[a-z0-9][a-z0-9_.-]*)+$")
_CODE = re.compile(r"^[^\s:][^\s:]*(?::[^\s:]+)*::([A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*(~[0-9]+)?)?$")

_EXPECTED = {
    "doc": "doc:st/<Model>/<id>",
    "tag": "tag:<namespace>:<value>",
    "code": "code:<path>::<qualified_name> (or code:<path>:: for the whole module)",
}
_SHAPE = {"doc": _DOC, "tag": _TAG, "code": _CODE}


def check_pointer(pointer: str) -> str:
    cls, sep, rest = pointer.partition(":")
    if not sep or cls not in _SHAPE:
        raise ValueError(
            f"Invalid pointer '{pointer}': expected a class prefix, one of " + ", ".join(_EXPECTED.values()) + "."
        )
    if _SHAPE[cls].fullmatch(rest) is None:
        raise ValueError(f"Invalid {cls} pointer '{pointer}': expected {_EXPECTED[cls]}.")
    return pointer


def check_pointers(value: object) -> object:
    """``None`` is an absent key (a document written before the field); anything that is not a
    list of strings is left to pydantic."""
    if value is None:
        return []
    if isinstance(value, list):
        for item in value:
            if isinstance(item, str):
                check_pointer(item)
    return value
