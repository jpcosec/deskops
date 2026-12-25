"""``RepositoryDoc``: one registered repository of the ecosystem and what it owns."""

from pydantic import Field, field_validator
from sldb.api import StructuredNLDoc

from ._template import template as _template


class RepositoryDoc(StructuredNLDoc):
    __artifact__ = {
        "id_pattern": "repo-{slug}",
        "status_default": "active",
        "tags": [],
    }
    """Model for registering a repository/tool within the opsys ecosystem."""

    __semantics__ = {
        "type": ["desk", "repository"],
        "class": ["declaration"],
        "workspace": ["desk", "registry"],
    }
    __template__ = _template("RepositoryDoc")

    name: str = Field(description="Short human-readable name of the repository.")
    id: str | None = Field(default=None, description="Stable unique identifier for the repository.")
    path: str | None = Field(default=None, description="Relative path to the repository root from the ecosystem root.")
    status: str = Field(
        default="active",
        description="Current status of the repository (e.g., active, maintenance, archived).",
    )
    description: str = Field(description="Markdown description of the repository's purpose and scope.")
    tags: list[str] = Field(
        default_factory=list,
        description="Semantic tags for categorization (e.g., type:tool, layer:infra).",
    )
    owns_paths: list[str] = Field(
        default_factory=list,
        description="Globs relative to the ecosystem root of the paths this repository owns.",
    )
    owns_topics: list[str] = Field(
        default_factory=list,
        description="Topics this repository owns (answers `deskops owner <topic>`).",
    )

    @field_validator("owns_paths", "owns_topics", mode="before")
    @classmethod
    def _missing_owns_is_empty(cls, value: object) -> object:
        # Cards written before these fields existed leave the template placeholder empty.
        return [] if value is None else value
