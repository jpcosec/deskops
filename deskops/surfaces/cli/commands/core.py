"""Core ``deskops`` handlers: ``about``, machine bootstrap and ``init`` of a new desk."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deskops.core.project_identity import IDENTITY_SLUG, read_project_identity, set_project_identity
from deskops.ops.bootstrap import SLDBBootstrap
from deskops.ops.desk_inspection import ensure_target_directory
from deskops.ops.desk_seed import seed_desk


class AboutCLI:
    def run(self, args: Any) -> int:
        # Resolved through the CLI module so a patched entrypoint stays visible.
        from deskops.surfaces.cli import main as main_module

        return main_module.print_about()


class BootstrapCLI:
    def run(self, args: Any) -> int:
        return SLDBBootstrap().ensure_machine_ready()


class InitCLI:
    def run(self, args: Any) -> int:  # noqa: C901  funcion legada compleja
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

        wanted_id = getattr(args, "id", None)
        if wanted_id is not None and not IDENTITY_SLUG.match(wanted_id):
            print(f"Error: Invalid project identity '{wanted_id}': use a slug (lowercase letters, digits and hyphens).")
            return 1
        existing_id = read_project_identity(target_path) if wanted_id else None

        result = seed_desk(target_path)
        if wanted_id and existing_id is None:
            set_project_identity(target_path, wanted_id)
            print(f"project_identity: {wanted_id}")
        elif wanted_id and existing_id != wanted_id:
            print(
                f"Warning: the desk already exists with project_identity {existing_id}; "
                f"left as is. Change it with: deskops repo whoami --set {wanted_id} --root {target_path}"
            )
        if result.wrote_anything:
            print(f"Scaffolded desk at {target_path / 'desk'}.")
            for path in result.created_paths:
                print(f"Wrote {path}")
            for path in result.rewritten_paths:
                print(f"Rewrote {path}")
        else:
            print(f"Desk already exists at {target_path / 'desk'}.")
        from deskops.core.lifecycle import write_lifecycle_graph
        from deskops.ops import desk_seed

        for change in write_lifecycle_graph(target_path, seeder=desk_seed):
            print(f"Lifecycle graph: {change}")
        # The store declares the package's tag namespaces for sldb's tag family (CC35d resto);
        # a declaration already equal is left alone.
        from deskops.core.atom_tags import sync_tag_declaration

        if sync_tag_declaration(target_path):
            print("Declared the tag namespaces in .sldb/store.yaml.")
        from deskops.ops.desk_seed import declare_desk_graph

        if declare_desk_graph(target_path):
            print("Declared the desk graph (project_graph) in .sldb/store.yaml.")
        print("Initialization complete.")
        return 0
