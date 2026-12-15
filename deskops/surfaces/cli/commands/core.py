"""Core ``deskops`` handlers: ``about``, machine bootstrap and ``init`` of a new desk."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deskops.core.project_identity import IDENTITY_SLUG, read_project_identity, set_project_identity
from deskops.operations import SLDBBootstrap, ensure_target_directory, seed_desk


class AboutCLI:
    def run(self, args: Any) -> int:
        # Resolved through the CLI module so a patched entrypoint stays visible.
        from deskops.surfaces.cli import main as main_module

        return main_module.print_about()


class BootstrapCLI:
    def run(self, args: Any) -> int:
        return SLDBBootstrap().ensure_machine_ready()


class InitCLI:
    def run(self, args: Any) -> int:
        target_path = Path(args.path).resolve()
        ok, error = ensure_target_directory(target_path)
        if not ok:
            print(error)
            return 1

        bootstrap = SLDBBootstrap()
        ready = bootstrap.ensure_machine_ready()
        if ready != 0:
            return ready

        local_store = bootstrap.init_local_store(target_path)
        if local_store != 0:
            return local_store

        identity_error = self._validate_project_identity(target_path, getattr(args, "id", None))
        if identity_error is not None:
            return identity_error

        wanted_id = getattr(args, "id", None)
        # Read before seeding, as before: seeding must not change which identity counts as existing.
        existing_id = read_project_identity(target_path) if wanted_id else None
        result = seed_desk(target_path)
        self._apply_project_identity(target_path, wanted_id, existing_id)
        self._report_scaffold(target_path, result)
        self._declare_store(target_path)
        print("Initialization complete.")
        return 0

    @staticmethod
    def _validate_project_identity(target_path: Path, wanted_id: str | None) -> int | None:
        """Reject a non-slug requested identity; return the exit code or None to continue."""
        if wanted_id is not None and not IDENTITY_SLUG.match(wanted_id):
            print(f"Error: Invalid project identity '{wanted_id}': use a slug (lowercase letters, digits and hyphens).")
            return 1
        return None

    @staticmethod
    def _apply_project_identity(target_path: Path, wanted_id: str | None, existing_id: str | None) -> None:
        """Set a fresh requested identity, or warn that an existing one is left as is."""
        if wanted_id and existing_id is None:
            set_project_identity(target_path, wanted_id)
            print(f"project_identity: {wanted_id}")
        elif wanted_id and existing_id != wanted_id:
            print(
                f"Warning: the desk already exists with project_identity {existing_id}; "
                f"left as is. Change it with: deskops repo whoami --set {wanted_id} --root {target_path}"
            )

    @staticmethod
    def _report_scaffold(target_path: Path, result: Any) -> None:
        """Print what seeding wrote (or that the desk already existed), file by file."""
        if not result.wrote_anything:
            print(f"Desk already exists at {target_path / 'desk'}.")
            return
        print(f"Scaffolded desk at {target_path / 'desk'}.")
        for path in result.created_paths:
            print(f"Wrote {path}")
        for path in result.rewritten_paths:
            print(f"Rewrote {path}")

    @staticmethod
    def _declare_store(target_path: Path) -> None:
        """Write lifecycle graph and store declarations (tags, desk graph) into the new store."""
        from deskops.operations import desk_seed, write_lifecycle_graph

        for change in write_lifecycle_graph(target_path, seeder=desk_seed):
            print(f"Lifecycle graph: {change}")
        # The store declares the package's tag namespaces for sldb's tag family (CC35d resto);
        # a declaration already equal is left alone.
        from deskops.operations import sync_tag_declaration

        if sync_tag_declaration(target_path):
            print("Declared the tag namespaces in .sldb/store.yaml.")
        from deskops.operations import declare_desk_graph

        if declare_desk_graph(target_path):
            print("Declared the desk graph (project_graph) in .sldb/store.yaml.")
