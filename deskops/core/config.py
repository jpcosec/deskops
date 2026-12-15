"""The desk's ``desk/config.json`` model: machine-local settings, sandbox, queue and version expectations."""

from __future__ import annotations

import copy
import json
import re
import warnings
from pathlib import Path
from typing import Any, Literal, get_args, get_origin

from pydantic import BaseModel, Field

from deskops.core.constants import CURRENT_DESK_FORMAT


class SandboxPolicy(BaseModel):
    enabled: bool = False
    sandbox_root: str | None = None


class VersionExpectations(BaseModel):
    desk_format: str = CURRENT_DESK_FORMAT
    model_version: str = "1.0.0"


class QueueJob(BaseModel):
    run: list[str] = Field(min_length=1, description="argv executed without a shell")
    timeout: int = Field(default=3600, gt=0, description="Seconds before the job is killed")
    retry_exit_codes: list[int] = Field(
        default_factory=list,
        description="Exit codes that leave the job pending for the next run instead of failing it",
    )


DEFAULT_WAKE_COMMAND = ["scion", "message", "--wake", "@{agent}", "--project", "{project}", "nota nueva: {note}"]


class IdentityConfig(BaseModel):
    scion_project: str = Field(min_length=1, description="Scion project of the desk's identity agent")
    agent: str = Field(min_length=1, description="Scion agent name of the desk's identity")
    wake: bool = Field(default=False, description="Wake the identity when a note reaches the inbox")
    command: list[str] = Field(
        default_factory=lambda: list(DEFAULT_WAKE_COMMAND),
        min_length=1,
        description="argv (no shell) with the markers {agent}, {project} and {note}",
    )


class IntegrateConfig(BaseModel):
    remote_url: str = Field(min_length=1, description="URL or path of the remote that receives the push")
    branch: str = Field(min_length=1, description="Remote branch that receives the code commit and the tip")
    suite: list[str] | None = Field(
        default=None,
        description="argv of the full suite, run in the clean copy (machine-local: usually in config.local.json; "
        "required by `deskops integrate`)",
    )
    suite_timeout: int = Field(default=5400, gt=0, description="Seconds before the suite is killed")
    tests_lock: str | None = Field(default=None, description="Lock file taken exclusively around the suite")
    tools_checkout: str | None = Field(default=None, description="Tools checkout updated after the push")
    push_env: dict[str, str] = Field(
        default_factory=dict, description="Environment added to the git push and gh commands"
    )
    mode: Literal["push", "pr"] = Field(
        default="push",
        description="'push' pushes the tip to the branch; 'pr' pushes task/<id> and opens a PR to the branch",
    )


class DispatchRole(BaseModel):
    role: str = Field(min_length=1, description="RoleDoc id or name")
    harness: str | None = Field(default=None, description="scion: runtime profile kind / scion harness")
    model_alias: str | None = Field(default=None, description="scion: model size alias")
    harness_auth: str | None = Field(default=None, description="scion: harness auth type")
    env_config: str | None = Field(default=None, description="scion: path passed to scion start --config")
    provider: str | None = Field(default=None, description="paseo: agent provider (pi, claude, codex, opencode...)")
    model: str | None = Field(default=None, description="paseo: model, passed as --model (default: the provider's own)")
    mode: str | None = Field(default=None, description="paseo: provider mode, passed as --mode (e.g. bypass)")


class DispatchRoles(BaseModel):
    executor: DispatchRole
    tester: DispatchRole


class DispatchConfig(BaseModel):
    runtime: Literal["scion", "paseo"] = Field(
        default="scion", description="Agent runtime: scion (one container per agent) or paseo (the local paseo daemon)"
    )
    project: str | None = Field(default=None, description="scion: project")
    workspace: str | None = Field(default=None, description="scion: absolute workspace path")
    templates_dir: str | None = Field(default=None, description="scion: project templates folder")
    context_file: str | None = Field(default=None, description="scion: context JSON path")
    roles: DispatchRoles
    roles_root: str | None = Field(
        default=None,
        description="Repo whose desk/roles holds the RoleDocs; default is the task root. Relative paths resolve "
        "against the task root.",
    )
    quick_gates: list[str] | None = Field(
        default=None,
        description="Optional argv of the fast gates the executor and the tester must run (rc 0) before the commit "
        "and the verdict.",
    )

    def missing_runtime_fields(self) -> list[str]:
        """The fields the runtime needs to launch an agent and this config lacks.

        Checked when dispatching, not when loading: the machine-local ones (workspace,
        templates_dir, context_file) live in the unversioned config.local.json, so a checkout
        on a machine that never dispatches must still load its desk config.
        """
        roles = {"executor": self.roles.executor, "tester": self.roles.tester}
        if self.runtime == "scion":
            missing = [f for f in ("project", "workspace", "templates_dir", "context_file") if not getattr(self, f)]
            return missing + [
                f"roles.{n}.{f}" for n, r in roles.items() for f in ("harness", "model_alias") if not getattr(r, f)
            ]
        return [f"roles.{n}.provider" for n, r in roles.items() if not r.provider]


class DeskConfig(BaseModel):
    project_identity: str = Field(default="unknown-project", description="Canonical project desk identity")
    versions: VersionExpectations = Field(default_factory=VersionExpectations)
    sandbox: SandboxPolicy = Field(default_factory=SandboxPolicy)
    atom_folder_axis: str | None = Field(
        default=None,
        description="Tag namespace used as the physical folder axis for atoms under desk/atoms/. Null keeps flat "
        "layout.",
    )
    queue_jobs: dict[str, QueueJob] = Field(
        default_factory=dict,
        description="Host queue job kinds: kind -> {run: argv, timeout: seconds}.",
    )
    dispatch: DispatchConfig | None = Field(
        default=None,
        description="deskops dispatch: agent runtime (scion or paseo) and per-role launch settings.",
    )
    identity: IdentityConfig | None = Field(
        default=None,
        description="Scion identity of the desk, woken by deskops when a note reaches the inbox (usually in "
        "config.local.json).",
    )
    integrate: IntegrateConfig | None = Field(
        default=None,
        description="deskops integrate: remote, branch, suite and tools checkout of the integration.",
    )
    unowned_target: str | None = Field(
        default=None,
        description="Registered repo id that receives `message send --to unowned` (what no repo owns).",
    )
    closeout_test_patterns: list[str] = Field(
        default_factory=list,
        description=(
            "Repo-relative glob patterns naming this repository's test files for the closeout "
            "evidence gate, e.g. 'test/**/*_test.cljc' for a Clojure suite. A pattern widens "
            "where tests may live; the file must still exist inside the repository."
        ),
    )
    queue_min_available_gb: int = Field(default=8, description="Minimum MemAvailable (GB) to start a queued job.")
    queue_max_psi_avg60: float = Field(default=10, description="Memory PSI some avg60 at or above which jobs wait.")
    load_warnings: list[str] = Field(default_factory=list, exclude=True)

    @property
    def has_load_warnings(self) -> bool:
        return bool(self.load_warnings)

    @classmethod
    def load(cls, desk_root: Path) -> DeskConfig:
        merged_data: dict[str, Any] = {}
        load_warnings: list[str] = []

        for config_path in (desk_root / "config.json", desk_root / "config.local.json"):
            file_data = _load_json_object(config_path, load_warnings)
            if file_data is None:
                continue
            merged_data = _deep_merge_dicts(merged_data, file_data)

        return cls(**merged_data, load_warnings=load_warnings)


def _load_json_object(path: Path, load_warnings: list[str]) -> dict[str, Any] | None:
    if not path.exists():
        return None

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        message = f"Failed to parse desk config {path}: {exc.msg}"
        load_warnings.append(message)
        warnings.warn(message, stacklevel=2)
        return None

    if not isinstance(data, dict):
        message = f"Desk config {path} must contain a JSON object at the top level."
        load_warnings.append(message)
        warnings.warn(message, stacklevel=2)
        return None

    return data


def _nested_model(field_type: Any) -> type[BaseModel] | None:
    """The ``BaseModel`` a field type wraps (``Optional[DispatchConfig]`` -> ``DispatchConfig``), else None."""
    if get_origin(field_type) in (dict, list):
        return None
    for arg in get_args(field_type) or (field_type,):
        if isinstance(arg, type) and issubclass(arg, BaseModel):
            return arg
    return None


def set_local_config_value(root: Path, key: str, raw_value: str) -> str:
    """Set one dotted ``key`` in ``desk/config.local.json`` (not versioned), validated as a ``DeskConfig``."""
    return set_config_value(root, key, raw_value, shared=False)


def set_config_value(root: Path, key: str, raw_value: str, *, shared: bool = False) -> str:
    """Set one dotted ``key`` in ``desk/config.json`` (``shared``) or ``desk/config.local.json``.

    ``raw_value`` is parsed as JSON (``600``, ``['sh', '-c', 'x']``, ``true``, an object) and falls
    back to a plain string, like ``deskops queue job set``. The merged config as ``DeskConfig.load``
    sees it (the versioned file with the local one over it, so ``config.local.json`` still wins)
    must validate and every segment of ``key`` must be a field of the model it traverses, otherwise
    neither file is touched. A ``shared`` write also refuses absolute paths and ``credential.helper``
    (what ``deskops doctor`` alerts on in the versioned file): those belong in the local file.
    """
    segments = _config_key_segments(key)
    _validate_config_key(key, segments)
    value = _parse_config_value(raw_value)
    if shared:
        _reject_versioned_value(key, value)
    filename = "config.json" if shared else "config.local.json"
    desk_dir = root / "desk"
    candidate = _candidate_config(desk_dir, filename, key, segments, value)
    merged = _merged_shared_config(desk_dir, candidate) if shared else _merged_config(desk_dir, candidate)
    _validate_merged_config(merged, key)
    target_path = desk_dir / filename
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(json.dumps(candidate, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return f"{key} = {json.dumps(value, ensure_ascii=False)}"


def _reject_versioned_value(key: str, value: Any) -> None:
    from deskops.core.errors import UsageError

    findings: list[str] = []
    _walk_config_value(value, key, findings)
    if findings:
        raise UsageError(f"Refusing to write {findings[0]} (use --local for machine-local values)")


def _config_key_segments(key: str) -> list[str]:
    from deskops.core.errors import UsageError

    segments = key.split(".")
    if not key or any(not segment for segment in segments):
        raise UsageError(f"Invalid config key '{key}': expected a dotted path such as dispatch.workspace")
    return segments


def _validate_config_key(key: str, segments: list[str]) -> None:
    from deskops.core.errors import UsageError

    model: type[BaseModel] | None = DeskConfig
    for segment in segments:
        if model is None:
            break
        if segment not in model.model_fields:
            valid = ", ".join(sorted(model.model_fields))
            raise UsageError(
                f"Unknown desk config key '{key}': '{segment}' is not a field of {model.__name__}. Valid fields: "
                f"{valid}"
            )
        model = _nested_model(model.model_fields[segment].annotation)


def _parse_config_value(raw_value: str) -> Any:
    try:
        return json.loads(raw_value)
    except json.JSONDecodeError:
        return raw_value


def _load_json_dict(path: Path, label: str, *, required: bool = False) -> dict[str, Any]:
    from deskops.core.errors import UsageError

    if not path.is_file():
        if required:
            raise UsageError(f"desk/{label} is not valid JSON: missing")
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise UsageError(f"desk/{label} is not valid JSON: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise UsageError(f"desk/{label} must contain a JSON object at the top level")
    return data


def _candidate_config(
    desk_dir: Path, filename: str, key: str, segments: list[str], value: Any
) -> dict[str, Any]:
    from deskops.core.errors import UsageError

    existing = _load_json_dict(desk_dir / filename, filename)
    candidate = copy.deepcopy(existing)
    node = candidate
    for segment in segments[:-1]:
        nxt = node.get(segment)
        if nxt is None:
            nxt = {}
            node[segment] = nxt
        elif not isinstance(nxt, dict):
            raise UsageError(
                f"Invalid config key '{key}': '{segment}' is already set to a non-object value in "
                f"desk/{filename}"
            )
        node = nxt
    node[segments[-1]] = value
    return candidate


def _merged_config(desk_dir: Path, candidate: dict[str, Any]) -> dict[str, Any]:
    merged = _load_json_dict(desk_dir / "config.json", "config.json")
    return _deep_merge_dicts(merged, candidate)


def _merged_shared_config(desk_dir: Path, candidate: dict[str, Any]) -> dict[str, Any]:
    local_data = _load_json_dict(desk_dir / "config.local.json", "config.local.json")
    return _deep_merge_dicts(candidate, local_data)


def _validate_merged_config(merged: dict[str, Any], key: str) -> None:
    from pydantic import ValidationError

    from deskops.core.errors import UsageError

    try:
        DeskConfig(**merged)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(part) for part in first.get("loc", ()))
        raise UsageError(f"Invalid value for {key}" + (f" ({where})" if where else "") + f": {first['msg']}") from exc


_ABSOLUTE_TOKEN = re.compile(r"""(?:^|[\s=\"'])(/[^\s'\"]+)""")


def _absolute_token(value: str) -> str | None:
    """The first absolute-path token inside a config string (``/mnt/x/y``, ``SRC=/mnt/x/y``), else None."""
    for match in _ABSOLUTE_TOKEN.finditer(value):
        token = match.group(1)
        if not token.startswith("//") and "/" in token[1:]:
            return token
    return None


def versioned_config_findings(desk_dir: Path) -> list[str]:
    """What in the versioned ``desk/config.json`` belongs in ``config.local.json`` instead.

    One line per absolute path found in a string (a whole value or a token inside a command) and
    per ``credential.helper`` (a key, or a value that mentions one, as ``push_env`` entries do);
    the local file is the place for both, so neither is ever echoed with its value. Anything else
    in ``config.json`` (branch, mode, remote_url, timeouts, retry_exit_codes) is versionable.
    """
    path = desk_dir / "config.json"
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [
            f"desk/config.json could not be read as JSON ({exc}); its absolute paths and credentials cannot be checked"
        ]
    if not isinstance(data, dict):
        return []
    findings: list[str] = []
    _walk_config_value(data, "", findings)
    return findings


def _credential_finding(dotted: str) -> str:
    return (
        f"desk/config.json {dotted}: credential.helper belongs in desk/config.local.json, not in the "
        f"versioned config (move it with: deskops config set --local {dotted} <valor> --root .)"
    )


def _walk_config_value(value: Any, dotted: str, findings: list[str]) -> None:
    if isinstance(value, dict):
        for name, item in value.items():
            child = f"{dotted}.{name}" if dotted else str(name)
            if name == "credential.helper":
                findings.append(_credential_finding(child))
            else:
                _walk_config_value(item, child, findings)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _walk_config_value(item, f"{dotted}[{index}]", findings)
    elif isinstance(value, str):
        if "credential.helper" in value:
            findings.append(_credential_finding(dotted))
        elif token := _absolute_token(value):
            findings.append(
                f"desk/config.json {dotted}: absolute path {token} belongs in desk/config.local.json "
                f"(move it with: deskops config set --local {dotted} <valor> --root .)"
            )


def _deep_merge_dicts(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = dict(base)
    for key, override_value in override.items():
        base_value = merged.get(key)
        if isinstance(base_value, dict) and isinstance(override_value, dict):
            merged[key] = _deep_merge_dicts(base_value, override_value)
        else:
            merged[key] = override_value
    return merged
