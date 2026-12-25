"""``RoleDoc``: an agent role (kind, model, tools, system prompt) materialized per runtime."""

from pydantic import Field
from sldb.api import StructuredNLDoc

from ._template import template as _template


class RoleDoc(StructuredNLDoc):
    model_config = {"extra": "forbid"}
    # `deskops add role --name <slug>` builds the id from the name. Role files keep
    # free names (deskops-executor.md), so selectors resolve any *.md in desk/roles.
    __artifact__ = {
        "id_pattern": "role-{slug}",
        "status_default": None,
        "tags": [],
    }
    __semantics__ = {
        "type": ["workflow", "role"],
        "class": ["declaration"],
        "workspace": ["desk", "roles"],
    }

    __template__ = _template("RoleDoc")

    id: str = Field(description="Stable role prompt identifier, conventionally 'role-<slug>'.")
    name: str = Field(description="Installed pi-agent role name, such as 'deskops-supervisor'.")
    description: str = Field(description="Short description of when to use this role prompt.")
    kind: str = Field(default="pi", description="Agent runtime kind (e.g. pi, claude, opencode).")
    model: str = Field(default="", description="Primary model ID.")
    fallback_models: list[str] = Field(default_factory=list, description="Fallback models.")
    tools: list[str] = Field(default_factory=list, description="Enabled tools.")
    system_prompt_mode: str = Field(default="replace", description="System prompt mode.")
    inherit_project_context: bool = Field(default=True, description="Inherit project context.")
    inherit_skills: bool = Field(default=True, description="Inherit project skills.")
    default_context: str = Field(default="fresh", description="Default context type (e.g. fork).")
    body: str = Field(description="Full role prompt markdown body after the YAML frontmatter.")
