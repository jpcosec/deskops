"""``RuntimeProfileDoc``: how one runtime kind translates role settings into its CLI flags."""

from pydantic import Field

from ._template import template as _template
from .base import PrimitiveDoc


class RuntimeProfileDoc(PrimitiveDoc):
    """How one runtime kind translates role settings into its CLI flags."""

    # `deskops add runtime-profile --title ...` builds the id from the title.
    __artifact__ = {
        "id_pattern": "runtime-{slug}",
        "status_default": None,
        "tags": [],
    }
    __semantics__ = {
        "type": ["workflow", "runtime_profile"],
        "class": ["declaration"],
        "workspace": ["desk", "runtimes"],
    }
    __template__ = _template("RuntimeProfileDoc")

    kind: str = Field(
        description="Runtime binary identifier this profile targets, matching RoleDoc.kind values (e.g. 'pi', "
        "'claude', 'codex')."
    )
    binary: str = Field(description="Executable name or path Herdr invokes to start this runtime kind.")
    model_flag: str = Field(
        default="",
        description="CLI flag used to pass the primary model id; empty means this runtime has no model flag.",
    )
    fallback_models_flag: str = Field(
        default="", description="CLI flag used to pass fallback model ids; empty means unsupported."
    )
    fallback_models_join: str = Field(
        default="comma",
        description="How multiple fallback model values are combined for fallback_models_flag: 'comma', 'space', or "
        "'repeat'.",
    )
    tools_flag: str = Field(
        default="", description="CLI flag used to pass the tool allowlist; empty means unsupported."
    )
    tools_join: str = Field(
        default="comma",
        description="How multiple tool values are combined for tools_flag: 'comma', 'space', or 'repeat'.",
    )
    system_prompt_flag: str = Field(
        default="", description="CLI flag used to append or override the system prompt; empty means unsupported."
    )
    system_prompt_delivery: str = Field(
        default="inline",
        description="How the system prompt text reaches the flag: 'inline' passes it directly as the flag value, "
        "'file' writes it to a session-scoped file and passes the file path.",
    )
    system_prompt: str | None = Field(
        default=None,
        description="Optional fixed system prompt text this profile carries (e.g. the isolated reviewer role); "
        "empty means the role provides the text.",
    )
    session_flag: str = Field(
        default="",
        description="CLI flag used to pass the session/transcript file path; empty means this runtime has no "
        "resumable session concept.",
    )
    extra_args: list[str] = Field(
        default_factory=list,
        description="Static CLI arguments always appended for this runtime, independent of role fields.",
    )
    unsupported_role_fields: list[str] = Field(
        default_factory=list,
        description="RoleDoc field names this runtime cannot honor; used to warn instead of silently dropping role "
        "settings.",
    )
    notes: str = Field(
        default="",
        description="Operational notes such as authentication requirements or version pins for this runtime.",
    )
