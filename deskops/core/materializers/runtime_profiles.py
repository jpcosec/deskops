"""Translate a RoleDoc + its matching RuntimeProfileDoc into CLI args.

Deliberately pure: no filesystem writes, no subprocess calls, no Herdr. The
caller decides where to write a file-delivered system prompt and where the
session path points; this module only knows how to fold role settings
through a runtime's declared flag vocabulary.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sldb.api import extract_payload

from deskops.core.models import RuntimeProfileDoc

JOIN_MODES = {"comma", "space", "repeat"}
SYSTEM_PROMPT_DELIVERIES = {"inline", "file"}

#: RoleDoc tools are written in pi vocabulary; harnesses with their own tool
#: names get them translated (first appearance order, no duplicates).
TOOL_NAMES_BY_HARNESS: dict[str, dict[str, str]] = {
    "claude": {
        "read": "Read",
        "grep": "Grep",
        "find": "Glob",
        "ls": "Glob",
        "bash": "Bash",
        "edit": "Edit",
        "write": "Write",
    },
}


def translate_tools(tools: list[str], kind: str | None) -> list[str]:
    table = TOOL_NAMES_BY_HARNESS.get(kind or "")
    if table is None:
        return list(tools)
    out: list[str] = []
    for tool in tools:
        if tool in table:
            translated = table[tool]
        elif tool in table.values():
            translated = tool  # already in the harness vocabulary
        else:
            raise ValueError(f"tool '{tool}' has no translation for harness {kind}")
        if translated not in out:
            out.append(translated)
    return out


def runtime_profiles_dir(root: Path) -> Path:
    return root / "desk" / "runtimes"


def iter_runtime_profile_paths(root: Path) -> list[Path]:
    directory = runtime_profiles_dir(root)
    if not directory.exists():
        return []
    return sorted(path for path in directory.glob("*.md") if path.is_file())


def load_runtime_profile(path: Path) -> dict[str, Any]:
    return extract_payload(RuntimeProfileDoc, path.read_text(encoding="utf-8"))


def load_runtime_profiles(root: Path) -> dict[str, dict[str, Any]]:
    """Map kind -> profile payload for every tracked RuntimeProfileDoc."""
    profiles: dict[str, dict[str, Any]] = {}
    for path in iter_runtime_profile_paths(root):
        data = load_runtime_profile(path)
        profiles[data["kind"]] = data
    return profiles


def _join_flag(flag: str, values: list[str], join: str) -> list[str]:
    if not values:
        return []
    if join == "repeat":
        return [item for value in values for item in (flag, value)]
    sep = "," if join == "comma" else " "
    return [flag, sep.join(values)]


def build_agent_spec_args(
    role_doc: dict[str, Any],
    profile: dict[str, Any],
    *,
    session_path: str | Path | None = None,
    system_prompt_path: str | Path | None = None,
) -> tuple[str, ...]:
    """Translate one RoleDoc + its matching RuntimeProfileDoc into CLI args.

    A flag is only emitted when the profile declares it AND the role has a
    meaningful (non-empty) value for that setting; an empty tools list or
    empty model must never surface as an explicit empty flag value.
    """
    args: list[str] = []
    args += _flagged_value(profile, "model_flag", role_doc.get("model"))
    args += _flagged_joined(
        profile, "fallback_models_flag", "fallback_models_join", role_doc.get("fallback_models") or []
    )
    tools = translate_tools(role_doc.get("tools") or [], profile.get("kind"))
    args += _flagged_joined(profile, "tools_flag", "tools_join", tools)
    args += _system_prompt_args(profile, role_doc.get("body"), system_prompt_path)
    args += _flagged_value(profile, "session_flag", str(session_path) if session_path else None)
    args += list(profile.get("extra_args") or [])
    return tuple(args)


def _flagged_value(profile: dict[str, Any], flag_key: str, value: Any) -> list[str]:
    if profile.get(flag_key) and value:
        return [profile[flag_key], value]
    return []


def _flagged_joined(profile: dict[str, Any], flag_key: str, join_key: str, values: list[str]) -> list[str]:
    if profile.get(flag_key) and values:
        return _join_flag(profile[flag_key], values, profile.get(join_key, "comma"))
    return []


def _system_prompt_args(profile: dict[str, Any], body: Any, system_prompt_path: str | Path | None) -> list[str]:
    if not (profile.get("system_prompt_flag") and body):
        return []
    if profile.get("system_prompt_delivery", "inline") == "file":
        return [profile["system_prompt_flag"], str(system_prompt_path)] if system_prompt_path else []
    return [profile["system_prompt_flag"], body]


def drift_check_runtime_bindings(root: Path) -> list[str]:
    """Cross-check every RoleDoc against the RuntimeProfileDoc for its kind.

    Two findings, both real capability-loss bugs rather than cosmetic drift:

    - a role's ``kind`` has no matching tracked RuntimeProfileDoc at all, so
      nothing in the fleet knows how to launch it;
    - a role declares ``tools`` or ``fallback_models`` that its runtime's
      profile has no flag for, and the profile does not list that field in
      ``unsupported_role_fields`` — meaning the setting would be silently
      dropped rather than deliberately acknowledged as unsupported.
    """
    from deskops.core.materializers.roles import iter_role_doc_paths, load_role_doc

    findings: list[str] = []
    profiles = load_runtime_profiles(root)
    for role_path in iter_role_doc_paths(root):
        role_doc = load_role_doc(role_path)
        role_name = role_doc.get("name") or role_path.stem
        kind = role_doc.get("kind")
        profile = profiles.get(kind)
        if profile is None:
            findings.append(f"missing runtime profile for kind '{kind}' (used by role '{role_name}')")
            continue

        unsupported = set(profile.get("unsupported_role_fields") or [])
        if role_doc.get("tools") and not profile.get("tools_flag") and "tools" not in unsupported:
            findings.append(
                f"silent capability loss: role '{role_name}' sets tools but runtime '{kind}' has no tools_flag "
                f"and does not list 'tools' in unsupported_role_fields"
            )
        if (
            role_doc.get("fallback_models")
            and not profile.get("fallback_models_flag")
            and "fallback_models" not in unsupported
        ):
            findings.append(
                f"silent capability loss: role '{role_name}' sets fallback_models but runtime '{kind}' has no "
                f"fallback_models_flag and does not list 'fallback_models' in unsupported_role_fields"
            )
    return findings
