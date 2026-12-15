"""``deskops repo`` handler: register, identify and remove repositories in the ecosystem registry."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any

from sldb.api import (
    SLDBStoreError,
    extract_payload,
    get_store_context,
    registered_model,
    render_model_with_roundtrip,
    tracked_documents,
    transaction,
)
from sldb.api import store_project_root as project_root

from deskops.core.models import RepositoryDoc
from deskops.operations import (
    EcosystemIdentity,
    doc_access,
    find_local_store,
    load_repository_registry,
    resolve_registered_root,
)


class RepoCLI:
    """Handle repository registration and discovery."""

    def run(self, args: Any) -> int:
        if args.repo_command == "register":
            return self.register(args)
        if args.repo_command == "whoami":
            return self.whoami(args)
        if args.repo_command == "remove":
            return self.remove(args)
        return 1

    def register(self, args: Any) -> int:
        name = args.name
        path = args.path_option or args.path
        if not path:
            print(
                "Error: repository path is required. Use 'deskops repo register <name> --path <abs>' or provide the "
                "positional path."
            )
            return 1
        repo_id = args.id or self._slug(name)
        store_context = self._register_store_context(args)
        if store_context is None:
            return 1
        store_path, root, desk_root = store_context
        resolved_repo_root = self._resolve_registered_root(root, path)
        payload = self._register_payload(args, name, repo_id, desk_root, resolved_repo_root)
        model = self._register_model(args, store_path)
        if model is None:
            return 1
        model_type = model[0]
        output_path = desk_root / "registry" / f"repo-{repo_id}.md"
        if self._register_preflight(args, store_path, desk_root, root, repo_id, resolved_repo_root, output_path):
            return 1
        rendered = self._render_registered(payload, model_type, store_path)
        if rendered is None:
            return 1
        self._write_registered(args, store_path, output_path, rendered, repo_id)
        self._warn_identity_mismatch(path, resolved_repo_root, repo_id)
        return 0

    @staticmethod
    def _csv_fields(raw: str | None) -> list[str]:
        return [t for p in (raw or "").split(",") if (t := p.strip())]

    def _register_store_context(self, args: Any) -> tuple[Path, Path, Path] | None:
        """(store, ecosystem root, desk root); prints the store error and returns None on failure."""
        try:
            store_path, root = self._store_context(args)
        except SLDBStoreError as e:
            print(f"Error: {e}")
            return None
        return store_path, root, self._desk_root(args)

    def _register_payload(
        self, args: Any, name: str, repo_id: str, desk_root: Path, resolved_repo_root: Path
    ) -> dict[str, Any]:
        return {
            "name": name,
            "id": repo_id,
            # Stored relative to the root of the repo that holds the registry directory
            # (desk/registry -> the desk's repo, ~/setup/desk/registry -> ~/setup), so the
            # entry resolves on any machine that checks the ecosystem out side by side.
            "path": self._registry_relative_path(desk_root / "registry", resolved_repo_root),
            "status": "active",
            "description": args.description or f"Repository for {name}.",
            "tags": self._csv_fields(args.tags),
            "owns_paths": self._csv_fields(getattr(args, "owns_paths", None)),
            "owns_topics": self._csv_fields(getattr(args, "owns_topics", None)),
        }

    @staticmethod
    def _register_model(args: Any, store_path: Path) -> tuple[Any, ...] | None:
        """The registered RepositoryDoc model triple, or None after printing why not."""
        try:
            return registered_model(store_path, "RepositoryDoc", args.pythonpath)
        except SLDBStoreError:
            print("Error: RepositoryDoc model is not registered in the store.")
            print("Register it first with: python -m sldb models add deskops.core.models:RepositoryDoc --store <path>")
        except (FileNotFoundError, OSError) as e:
            print(f"Error: cannot read store at {store_path}: {e}")
        return None

    @staticmethod
    def _register_preflight(
        args: Any,
        store_path: Path,
        desk_root: Path,
        root: Path,
        repo_id: str,
        resolved_repo_root: Path,
        output_path: Path,
    ) -> bool:
        """True (already printed) when the repo file/id/root/store registration already exists."""
        if output_path.exists():
            print(f"Error: Repository file already exists at {output_path}")
            return True
        try:
            existing_entries = load_repository_registry(desk_root, root)
        except SLDBStoreError as e:
            print(f"Error: {e}")
            return True
        for existing_entry in existing_entries:
            if existing_entry.id == repo_id:
                print(f"Error: Repository id '{repo_id}' is already registered by {existing_entry.source_path}.")
                return True
            if existing_entry.repo_root is not None and resolved_repo_root == existing_entry.repo_root:
                print(
                    "Error: Repository root "
                    f"'{resolved_repo_root}' is already registered as '{existing_entry.id}' by "
                    f"{existing_entry.source_path}."
                )
                return True
        if tracked_documents(store_path, [f"RepositoryDoc/repo-{repo_id}"]):
            print(f"Error: Repository repo-{repo_id} is already registered in the store.")
            return True
        return False

    @staticmethod
    def _render_registered(payload: dict[str, Any], model_type: Any, store_path: Path) -> str | None:
        """Roundtrip-rendered markdown, or None after printing the validation differences."""
        report = render_model_with_roundtrip(model_type, payload, store_path=store_path)
        if report["ok"]:
            return report["markdown"]
        print("Error: Repository registration failed validation.")
        for field, change in report["differences"].items():
            print(f"  - {field}: expected {change['expected']!r}, got {change['actual']!r}")
        return None

    @staticmethod
    def _write_registered(args: Any, store_path: Path, output_path: Path, rendered: str, repo_id: str) -> None:
        """Write the registry file and track it in one transaction."""
        with transaction(store_path, args.pythonpath) as tx:
            tx.write_file(output_path, (rendered + "\n").encode("utf-8"))
            print(f"Wrote {output_path}")
            tx.track(output_path, "RepositoryDoc", f"repo-{repo_id}")
        print(f"Tracked 'repo-{repo_id}'")

    @staticmethod
    def _warn_identity_mismatch(path: str, resolved_repo_root: Path, repo_id: str) -> None:
        """Warn (stderr) when the repo's own desk declares a different project_identity."""
        from deskops.core.project_identity import read_project_identity

        desk_identity = read_project_identity(resolved_repo_root)
        if desk_identity is not None and desk_identity != repo_id:
            print(
                f"el desk de {path} dice project_identity {desk_identity}; "
                f"alinéalo con deskops repo whoami --set {repo_id} --root {path}",
                file=sys.stderr,
            )

    def remove(self, args: Any) -> int:
        root = Path(args.root).resolve()
        desk_root = root / "desk"
        try:
            entries = load_repository_registry(desk_root, root)
        except SLDBStoreError as e:
            print(f"Error: {e}")
            return 1

        selector = args.selector
        matches = [entry for entry in entries if selector in {entry.id, entry.source_path.stem, f"repo-{entry.id}"}]
        if not matches:
            known = ", ".join(sorted(entry.id for entry in entries)) or "(none)"
            print(f"Error: Repository '{selector}' is not registered. Registered ids: {known}")
            return 1
        if len(matches) > 1:
            paths = ", ".join(str(entry.source_path) for entry in matches)
            print(f"Error: Repository selector '{selector}' is ambiguous: {paths}")
            return 1

        entry = matches[0]
        doc_access.delete_doc(root, entry.source_path)
        print(entry.source_path)
        return 0

    def whoami(self, args: Any) -> int:
        if getattr(args, "set_identity", None) is not None:
            from deskops.core.errors import UsageError
            from deskops.core.project_identity import set_project_identity

            try:
                previous = set_project_identity(Path(args.root).resolve(), args.set_identity)
            except UsageError as e:
                print(f"Error: {e}")
                return 1
            print(f"project_identity: {previous} -> {args.set_identity}")
            return 0
        try:
            project_id = EcosystemIdentity(args.store).what_repository_am_i_in(
                Path(args.root), require_registry_match=True
            )
        except SLDBStoreError as e:
            print(f"Error: {e}")
            return 1
        print(project_id)
        return 0

    def _slug(self, text: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
        return slug or "repo"

    def _desk_root(self, args: Any) -> Path:
        if args.store:
            return (project_root(Path(args.store).resolve()) / "desk").resolve()
        local_store = find_local_store()
        if local_store is not None:
            return (project_root(local_store) / "desk").resolve()
        return (Path.cwd() / "desk").resolve()

    def _store_context(self, args: Any) -> tuple[Path, Path]:
        if args.store:
            try:
                return get_store_context(args.store)
            except (SLDBStoreError, FileNotFoundError, OSError) as e:
                raise SLDBStoreError(str(e)) from e
        local_store = find_local_store()
        if local_store is None:
            raise SLDBStoreError("No store found to anchor the registry.")
        return local_store, project_root(local_store)

    def _resolve_registered_root(self, ecosystem_root: Path, repo_path: str) -> Path:
        return resolve_registered_root(ecosystem_root, repo_path)

    def _registry_relative_path(self, registry_dir: Path, repo_root: Path) -> str:
        """``repo_root`` relative to the repo containing ``registry_dir`` (its grandparent)."""
        registry_repo_root = registry_dir.resolve().parent.parent
        return Path(os.path.relpath(repo_root, registry_repo_root)).as_posix()


class OwnerCLI:
    """`deskops owner <path|topic>`: which registered repo owns it."""

    def run(self, args: Any) -> int:
        import fnmatch

        from deskops.operations import ecosystem_registry_dir

        root = Path(args.root).resolve()
        loaded = self._load_owner_entries(root)
        if loaded is None:
            return 1
        entries, owners = loaded
        eco_root = ecosystem_registry_dir().parent.parent
        target = args.target
        matches = self._match_by_owns_paths(owners, target, eco_root, fnmatch)
        if not matches and self._looks_like_path(target):
            matches = self._match_by_repo_root(entries, target, eco_root)
        if not matches:
            matches = self._match_by_topic(owners, target)
        return self._report_owner_matches(matches)

    @staticmethod
    def _looks_like_path(target: str) -> bool:
        return "/" in target or target.startswith((".", "~")) or Path(target).exists()

    @staticmethod
    def _load_owner_entries(root: Path) -> tuple[dict[str, Any], dict[str, Any]] | None:
        """Registered entries by id and their payloads; None after printing the registry error."""
        from deskops.operations import load_ecosystem_registry

        try:
            entries = {e.id: e for e in load_ecosystem_registry()}
            for e in load_repository_registry(root / "desk", root):
                entries[e.id] = e
        except SLDBStoreError as e:
            print(f"Error: {e}")
            return None
        owners = {
            entry_id: extract_payload(RepositoryDoc, entry.source_path.read_text(encoding="utf-8"))
            for entry_id, entry in entries.items()
        }
        return entries, owners

    def _match_by_owns_paths(
        self, owners: dict[str, Any], target: str, eco_root: Path, fnmatch: Any
    ) -> list[str]:
        """Repo ids whose owns_paths glob covers the target, keeping only the longest glob."""
        rel = self._relative(target, eco_root)
        best = -1
        matches: list[str] = []
        for repo_id, payload in owners.items():
            for glob in payload.get("owns_paths") or []:
                if rel is None or not self._glob_covers(glob, rel, fnmatch):
                    continue
                if len(glob) > best:
                    best, matches = len(glob), [repo_id]
                elif len(glob) == best and repo_id not in matches:
                    matches.append(repo_id)
        return matches

    @staticmethod
    def _match_by_repo_root(entries: dict[str, Any], target: str, eco_root: Path) -> list[str]:
        """Repo ids of the deepest registered root containing the target path."""
        absolute = Path(target).expanduser()
        absolute = absolute if absolute.is_absolute() else eco_root / absolute
        absolute = absolute.resolve()
        deepest = -1
        matches: list[str] = []
        for entry in entries.values():
            if entry.repo_root is None:
                continue
            if absolute == entry.repo_root or entry.repo_root in absolute.parents:
                depth = len(entry.repo_root.parts)
                if depth > deepest:
                    deepest, matches = depth, [entry.id]
                elif depth == deepest and entry.id not in matches:
                    matches.append(entry.id)
        return matches

    @staticmethod
    def _match_by_topic(owners: dict[str, Any], target: str) -> list[str]:
        return [rid for rid, p in owners.items() if target in (p.get("owns_topics") or [])]

    @staticmethod
    def _report_owner_matches(matches: list[str]) -> int:
        if not matches:
            print("sin dueno")
            return 1
        if len(matches) > 1:
            for repo_id in sorted(matches):
                print(repo_id)
            return 2
        print(matches[0])
        return 0

    @staticmethod
    def _relative(target: str, eco_root: Path) -> str | None:
        path = Path(target).expanduser()
        if path.is_absolute():
            try:
                return path.resolve().relative_to(eco_root).as_posix()
            except ValueError:
                return None
        return Path(os.path.normpath(target)).as_posix()

    @staticmethod
    def _glob_covers(glob: str, rel: str, fnmatch: Any) -> bool:
        glob = glob.rstrip("/")
        if fnmatch.fnmatchcase(rel, glob):
            return True
        # A glob also covers everything under a directory it matches.
        parts = rel.split("/")
        return any(fnmatch.fnmatchcase("/".join(parts[:i]), glob) for i in range(1, len(parts)))
