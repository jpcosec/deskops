"""Ecosystem identity: resolve repositories, stores and desk roots through the registry."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from sldb.api import get_store_context
from sldb.core.exceptions import SLDBStoreError
from sldb.runtime.validation import extract_model_data
from sldb.store.layout import project_root, store_exists

from deskops.core.config import DeskConfig
from deskops.core.models import RepositoryDoc

UNKNOWN_PROJECT_IDENTITY = "unknown-project"

#: Environment variable naming the ecosystem registry directory (``.../desk/registry``).
ECOSYSTEM_REGISTRY_ENV = "DESKOPS_ECOSYSTEM_REGISTRY"
#: The ecosystem registry every repo of the user can read when its own registry does not
#: list a target: the ``desk/registry`` of the user's ``~/setup`` control repo.
DEFAULT_ECOSYSTEM_REGISTRY = "~/setup/desk/registry"


@dataclass(frozen=True)
class RegisteredRepository:
    id: str
    name: str | None
    source_path: Path
    relative_path: str | None
    repo_root: Path | None

    @property
    def desk_root(self) -> Path | None:
        if self.repo_root is None:
            return None
        return self.repo_root / "desk"


def find_context_root(start: Path | None = None) -> Path:
    """Return the nearest ancestor that looks like a project boundary.

    The upward walk stops at the first directory containing ``desk/`` or
    ``.git``. Nothing above that boundary is considered, so a sandbox nested
    inside a repository never falls through to the repository's store or
    registry. With no matching ancestor the current directory is the boundary.
    """
    current = (start or Path.cwd()).resolve()
    if current.is_file():
        current = current.parent
    for directory in [current, *current.parents]:
        if (directory / "desk").is_dir() or (directory / ".git").exists():
            return directory
    return current


def find_local_store(start: Path | None = None) -> Path | None:
    """Return the store at the project boundary, never an ancestor's store."""
    candidate = find_context_root(start) / ".sldb"
    return candidate if store_exists(candidate) else None


def resolve_store_context(store_arg: str | None) -> tuple[Path, Path]:
    if store_arg:
        return get_store_context(store_arg)
    local_store = find_local_store()
    if local_store is None:
        raise SLDBStoreError("No local store found. Use --store to anchor the repo lookup.")
    return local_store, project_root(local_store)


def load_repository_registry(registry_desk_root: Path, ecosystem_root: Path) -> list[RegisteredRepository]:
    registry_dir = registry_desk_root / "registry"
    if not registry_dir.exists():
        return []

    entries: list[RegisteredRepository] = []
    for path in sorted(registry_dir.glob("repo-*.md")):
        payload = extract_model_data(RepositoryDoc, path.read_text(encoding="utf-8"))
        repo_id = str(payload.get("id") or path.stem.removeprefix("repo-"))
        repo_path = payload.get("path")
        resolved_root = resolve_registered_root(ecosystem_root, repo_path)
        entries.append(
            RegisteredRepository(
                id=repo_id,
                name=payload.get("name"),
                source_path=path.resolve(),
                relative_path=repo_path,
                repo_root=resolved_root,
            )
        )

    _raise_on_duplicate_ids(entries)
    _raise_on_duplicate_roots(entries)
    return entries


def resolve_registered_repo(
    entries: list[RegisteredRepository],
    repo_id: str,
    *,
    registry_dir: Path | None = None,
) -> RegisteredRepository:
    matches = [entry for entry in entries if entry.id == repo_id]
    if not matches:
        raise SLDBStoreError(_missing_repository_message(repo_id, entries, registry_dir=registry_dir))
    if len(matches) > 1:
        raise SLDBStoreError(_duplicate_id_message(repo_id, matches))
    return matches[0]


def resolve_registered_repo_by_root(
    entries: list[RegisteredRepository],
    repo_root: Path,
) -> RegisteredRepository | None:
    candidate = repo_root.resolve()
    matches = [
        entry
        for entry in entries
        if entry.repo_root is not None and (candidate == entry.repo_root or _is_relative_to(candidate, entry.repo_root))
    ]
    if not matches:
        return None
    if len(matches) > 1:
        joined = ", ".join(f"{entry.id} ({entry.repo_root})" for entry in matches)
        raise SLDBStoreError(f"Repository root '{candidate}' is ambiguous in registry; matches: {joined}.")
    return matches[0]


class EcosystemIdentity:
    """Canonical resolution path answering 'what repository am I in right now' and 'how do I find another'."""

    def __init__(self, store_arg: str | None) -> None:
        self.store_path, self.ecosystem_root = resolve_store_context(store_arg)
        self.registry_desk_root = self.ecosystem_root / "desk"
        self.registry_dir = self.registry_desk_root / "registry"
        self.entries = load_repository_registry(self.registry_desk_root, self.ecosystem_root)

    def what_repository_am_i_in(  # noqa: C901  funcion legada compleja
        self,
        repo_root: Path,
        *,
        require_registry_match: bool,
        allow_unregistered: bool = False,
        default_to_directory_name: bool = False,
    ) -> str | None:
        """Resolve the identity of the repo at ``repo_root``.

        ``allow_unregistered`` lets a repo whose desk config names it fall back
        to that config when the local registry does not list it at all. That is
        the `message ack` case: creating a register for somebody else must not
        hide the repo's own identity.

        ``default_to_directory_name`` resolves a desk without
        ``project_identity`` from its directory name instead of failing, which
        lets a message be delivered to a desk that never configured itself.
        """
        repo_root = repo_root.resolve()
        desk_root = repo_root / "desk"
        config_identity = UNKNOWN_PROJECT_IDENTITY
        if desk_root.exists():
            config = DeskConfig.load(desk_root)
            config_identity = (config.project_identity or UNKNOWN_PROJECT_IDENTITY).strip() or UNKNOWN_PROJECT_IDENTITY

        entry_by_root = resolve_registered_repo_by_root(self.entries, repo_root)

        if not self.entries:
            if require_registry_match and config_identity == UNKNOWN_PROJECT_IDENTITY:
                if default_to_directory_name:
                    return repo_root.name
                raise SLDBStoreError("Desk config project_identity is not established (found 'unknown-project').")
            return config_identity if config_identity != UNKNOWN_PROJECT_IDENTITY else None

        if require_registry_match:
            if config_identity == UNKNOWN_PROJECT_IDENTITY:
                if not default_to_directory_name:
                    raise SLDBStoreError("Desk config project_identity is not established (found 'unknown-project').")
                return entry_by_root.id if entry_by_root is not None else repo_root.name
            matches = [entry for entry in self.entries if entry.id == config_identity]
            if not matches and allow_unregistered:
                if entry_by_root is not None:
                    raise SLDBStoreError(
                        f"Desk config project_identity '{config_identity}' disagrees with registry root match "
                        f"'{entry_by_root.id}' for '{repo_root}'."
                    )
                return config_identity
            repo_by_id = resolve_registered_repo(self.entries, config_identity, registry_dir=self.registry_dir)
            if entry_by_root is None:
                raise SLDBStoreError(_unregistered_current_repo_message(repo_root, registry_dir=self.registry_dir))
            if repo_by_id.id != entry_by_root.id:
                raise SLDBStoreError(
                    f"Desk config project_identity '{config_identity}' disagrees with registry root match "
                    f"'{entry_by_root.id}' for '{repo_root}'."
                )
            return config_identity
        else:
            if entry_by_root is None:
                if allow_unregistered and config_identity != UNKNOWN_PROJECT_IDENTITY:
                    return config_identity
                return None
            if config_identity != UNKNOWN_PROJECT_IDENTITY and config_identity != entry_by_root.id:
                raise SLDBStoreError(
                    f"Desk config project_identity '{config_identity}' disagrees with registry id "
                    f"'{entry_by_root.id}' for '{entry_by_root.repo_root}'."
                )
            return entry_by_root.id

    def how_do_i_find_another(self, repo_id: str) -> Path:
        """The desk of ``repo_id``: the local registry first, then the ecosystem registry."""
        if any(entry.id == repo_id for entry in self.entries):
            entry = resolve_registered_repo(self.entries, repo_id, registry_dir=self.registry_dir)
        else:
            entry = _ecosystem_entry(repo_id, self.entries, self.registry_dir)
        if entry.desk_root is None:
            raise SLDBStoreError(f"Repository id '{repo_id}' has no registered root path.")
        return entry.desk_root.resolve()


def ecosystem_registry_dir() -> Path:
    """The ecosystem registry: ``$DESKOPS_ECOSYSTEM_REGISTRY``, else ``~/setup/desk/registry``."""
    raw = os.environ.get(ECOSYSTEM_REGISTRY_ENV, "").strip() or DEFAULT_ECOSYSTEM_REGISTRY
    return Path(raw).expanduser()


def load_ecosystem_registry() -> list[RegisteredRepository]:
    """Entries of the ecosystem registry; relative paths resolve against its repo root."""
    registry_dir = ecosystem_registry_dir()
    desk_root = registry_dir.parent
    return load_repository_registry(desk_root, desk_root.parent)


def find_registered_desk(repo_id: str, store_arg: str | None = None) -> Path:
    """The desk of a registered repo, resolvable from any repo of the ecosystem.

    The sender's own registry answers first (when the sender has a store); a repo it does
    not list is looked up in the ecosystem registry (``ecosystem_registry_dir``), so a repo
    that never registered its neighbours can still write to them. The registered root must
    exist on this machine: a path that only exists on another machine is an error, never a
    directory to create.
    """
    try:
        desk_root = EcosystemIdentity(store_arg).how_do_i_find_another(repo_id)
    except SLDBStoreError as exc:
        if store_arg:
            raise
        # No local store to anchor a local registry: the ecosystem registry alone answers.
        entry = _ecosystem_entry(repo_id, [], None)
        if entry.desk_root is None:
            raise SLDBStoreError(f"Repository id '{repo_id}' has no registered root path.") from exc
        desk_root = entry.desk_root.resolve()
    if not desk_root.parent.is_dir():
        raise SLDBStoreError(
            f"Repository id '{repo_id}' is registered at '{desk_root.parent}', which does not exist "
            "on this machine. Fix its path in the registry (a '~/...' path resolves on every machine)."
        )
    return desk_root


def _ecosystem_entry(
    repo_id: str,
    local_entries: list[RegisteredRepository],
    local_registry_dir: Path | None,
) -> RegisteredRepository:
    registry_dir = ecosystem_registry_dir()
    is_local = local_registry_dir is not None and registry_dir.resolve() == local_registry_dir.resolve()
    entries = [] if is_local else load_ecosystem_registry()
    matches = [entry for entry in entries if entry.id == repo_id]
    if not matches:
        raise SLDBStoreError(
            _missing_repository_message(repo_id, [*local_entries, *entries], registry_dir=local_registry_dir)
            + f" The ecosystem registry at '{registry_dir}' does not list it either."
        )
    return resolve_registered_repo(entries, repo_id, registry_dir=registry_dir)


def _raise_on_duplicate_ids(entries: list[RegisteredRepository]) -> None:
    by_id: dict[str, list[RegisteredRepository]] = {}
    for entry in entries:
        by_id.setdefault(entry.id, []).append(entry)
    for repo_id, matches in by_id.items():
        if len(matches) > 1:
            raise SLDBStoreError(_duplicate_id_message(repo_id, matches))


def _raise_on_duplicate_roots(entries: list[RegisteredRepository]) -> None:
    by_root: dict[Path, list[RegisteredRepository]] = {}
    for entry in entries:
        if entry.repo_root is None:
            continue
        by_root.setdefault(entry.repo_root, []).append(entry)
    for root, matches in by_root.items():
        if len(matches) > 1:
            ids = ", ".join(f"{entry.id} [{entry.source_path}]" for entry in matches)
            raise SLDBStoreError(f"Duplicate repository root '{root}' in registry: {ids}.")


def _duplicate_id_message(repo_id: str, matches: list[RegisteredRepository]) -> str:
    locations = ", ".join(str(entry.source_path) for entry in matches)
    return f"Duplicate repository id '{repo_id}' in registry: {locations}."


def _missing_repository_message(repo_id: str, entries: list[RegisteredRepository], *, registry_dir: Path | None) -> str:
    registry_hint = f" at '{registry_dir}'" if registry_dir is not None else ""
    found = ", ".join(sorted(e.id for e in entries)) if entries else "none"
    return (
        f"Repository id '{repo_id}' not found in registry{registry_hint} (found: {found}). "
        "Supported path: run 'deskops repo register <name> --path <abs>' "
        "or add an entry to the ecosystem registry."
    )


def _unregistered_current_repo_message(repo_root: Path, *, registry_dir: Path | None) -> str:
    registry_hint = f" at '{registry_dir}'" if registry_dir is not None else ""
    return (
        f"Current repository root '{repo_root}' is not registered in the ecosystem registry{registry_hint}. "
        f"Supported path: run 'deskops repo register <name> --path {repo_root}' "
        "or add an entry to the ecosystem registry."
    )


def resolve_registered_root(ecosystem_root: Path, repo_path: str | None) -> Path | None:
    if not repo_path:
        return None
    candidate = Path(repo_path).expanduser()
    if candidate.is_absolute():
        return candidate.resolve()
    return (ecosystem_root / candidate).resolve()


def _is_relative_to(path: Path, other: Path) -> bool:
    try:
        path.relative_to(other)
    except ValueError:
        return False
    return True
