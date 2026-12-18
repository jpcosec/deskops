"""``AtomDoc``: a knowledge unit answering one question facet, with its namespaced tags."""

import re
from enum import StrEnum
from typing import Annotated

from pydantic import Field, field_validator
from sldb.api import StructuredNLDoc

from ._template import template as _template
from .crossroad import check_domain_path
from .pointers import check_pointers

ATOM_TAG_PATTERN = r"^[a-z][a-z0-9_-]*:[a-z0-9][a-z0-9_.-]*$"
# Dot-separated, no empty segment; checked by check_atom_tags, not the schema pattern (contract hash).
ATOM_TAG_SEGMENTS_PATTERN = r"^[a-z][a-z0-9_-]*:[a-z0-9][a-z0-9_-]*(\.[a-z0-9_-]+)*$"
DOMAIN_NAMESPACE = "domain"
_ATOM_TAG = re.compile(ATOM_TAG_PATTERN)
_ATOM_TAG_SEGMENTS = re.compile(ATOM_TAG_SEGMENTS_PATTERN)


class AtomQuestion(StrEnum):
    WHAT = "what"
    WHY = "why"
    HOW = "how"
    HOW_NOT = "how_not"
    WHEN = "when"
    WHERE = "where"
    FOR_WHOM = "for_whom"


AtomTag = Annotated[
    str,
    Field(
        pattern=ATOM_TAG_PATTERN,
        description="Namespaced semantic tag in the form namespace:value.",
    ),
]


def _slug_form(text: str) -> str:
    lowered = "".join(ch.lower() if ch.isalnum() else "-" for ch in text)
    parts = [part for part in lowered.split("-") if part]
    return ("-".join(parts) or "item")[:100].rstrip("-")


def check_slug_id(value: object, prefix: str, label: str) -> object:
    """``<prefix><slug>``, where the slug is already in slug form. Anything else is left to pydantic."""
    if not isinstance(value, str):
        return value
    slug = value.removeprefix(prefix)
    if not value.startswith(prefix) or not slug or slug != _slug_form(slug):
        raise ValueError(f"{label} id must follow slug convention {prefix}<slug>: {value}")
    return value


def check_atom_tags(tags: object) -> object:
    """Each tag is ``namespace:value``; each ``domain:`` value is a domain path (its own, more
    specific message), and any other value has no empty dot segment. Anything that is not a list
    of strings is left to pydantic."""
    if not isinstance(tags, list):
        return tags
    for tag in tags:
        if not isinstance(tag, str):
            continue
        if _ATOM_TAG.fullmatch(tag) is None:
            raise ValueError(f"Invalid atom tag '{tag}'. Expected namespace:value.")
        namespace, value = tag.split(":", 1)
        if namespace == DOMAIN_NAMESPACE:
            check_domain_path(value)
        elif _ATOM_TAG_SEGMENTS.fullmatch(tag) is None:
            raise ValueError(
                f"Invalid atom tag '{tag}': the value has an empty segment; separate non-empty segments with single "
                f"dots."
            )
    return tags


def domain_paths(tags: list[str]) -> list[str]:
    """Values of the ``domain:`` tags, in order."""
    values: list[str] = []
    for tag in tags:
        match = _ATOM_TAG.fullmatch(str(tag))
        if match is not None and str(tag).split(":", 1)[0] == DOMAIN_NAMESPACE:
            values.append(str(tag).split(":", 1)[1])
    return values


class AtomDoc(StructuredNLDoc):
    __artifact__ = {
        "id_pattern": "atom-{slug}",
        "status_default": None,
        "tags": ["system:deskops", "topic:atoms"],
    }
    __semantics__ = {
        "type": ["knowledge", "atom"],
        "workspace": ["desk", "atoms"],
    }
    __template__ = _template("AtomDoc")

    id: str = Field(description="Stable, unique atom identifier, conventionally 'atom-<slug>'.")
    title: str = Field(description="Short, descriptive title for the atomic knowledge unit.")
    five_wh_one_plus: AtomQuestion = Field(
        description=(
            "The single 5WH1+ question this atom answers: one of what, why, how, how_not, when, where, for_whom."
        )
    )
    answer: str = Field(
        description=("The curated raw answer to the selected 5WH1+ question, written as one stable knowledge unit.")
    )
    tags: list[AtomTag] = Field(
        default_factory=list,
        description=(
            "Namespaced semantic tags used for retrieval and grouping, each in the "
            "form namespace:value (e.g. system:deskops, topic:templates). Tags do "
            "not encode lifecycle, relations, evidence, or materialization."
        ),
    )
    provenance: str | None = Field(
        default=None,
        description=(
            "Optional URL or path to the authoritative source of this atom's "
            "knowledge. Used for traceability and provenance tracking."
        ),
    )

    conversation_ref: str | None = Field(
        default=None,
        description=(
            'Optional conversation reference in the form "<thread>/<message id>" or just "<thread>" (e.g. '
            '"#acuerdos-sldb1/1234"); empty is not written.'
        ),
    )

    pointers: list[str] = Field(
        default_factory=list,
        description=(
            "Where this applies, as pointers with a class prefix: 'doc:<Model>:<id>', "
            "'tag:<namespace>:<value>' or 'code:<path>::<qualified_name>'. Optional; the free-text "
            "where/files stay as they are."
        ),
    )

    @field_validator("pointers", mode="before")
    @classmethod
    def _pointers_are_well_formed(cls, value: object) -> object:
        return check_pointers(value)

    @field_validator("conversation_ref", mode="before")
    @classmethod
    def _blank_conversation_ref_is_absent(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value.strip() if isinstance(value, str) else value

    @field_validator("id", mode="before")
    @classmethod
    def _id_follows_the_slug_convention(cls, value: object) -> object:
        return check_slug_id(value, "atom-", "atom")

    @field_validator("tags", mode="before")
    @classmethod
    def _tags_are_namespaced(cls, tags: object) -> object:
        from ._tags import canonical_tags

        return check_atom_tags(canonical_tags(tags, cls) if isinstance(tags, list) else tags)
