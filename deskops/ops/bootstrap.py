"""Creates a desk's local sldb store and registers the deskops models in it, for ``deskops init``/``desk update``."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

from sldb.api import inherit_model, init_relations, init_store, link_store

from deskops.core.models.registry import BASE_MODEL_NAMES, MODEL_REFS  # noqa: F401
from deskops.core.paths import package_pythonpath

DESKOPS_STORE_LINK = "deskops"

# ``MODEL_REFS``/``BASE_MODEL_NAMES`` are re-exported from ``deskops.core.models.registry``
# (layer R3 in capas.md) for the existing callers that read the table through bootstrap;
# the import itself lives with the top-of-file imports above.


class SLDBBootstrap:
    def ensure_machine_ready(self) -> int:
        return self.ensure_global_store_and_models()

    def default_pythonpath(self) -> str:
        return package_pythonpath()

    def ensure_global_store_and_models(self) -> int:
        global_store = Path.home() / ".sldb"
        if not global_store.exists():
            print(f"Initializing global store at {global_store}...")
            try:
                self._init_store(Path.home())
            except RuntimeError as exc:
                print(f"Error: {exc}")
                return 1

        # The global store is a model registry, not a desk: it registers the models but
        # does not receive the view seeds a desk's own store gets from the package.
        result = self._register_models(global_store, seed_views=False)
        if result != 0:
            return result

        print("Global deskops model registry is ready.")
        return 0

    def init_local_store(self, target_path: Path) -> int:
        local_store = target_path / ".sldb"
        if local_store.exists():
            from deskops.ops.migrations.sldb_layout import old_layout_message

            if message := old_layout_message(target_path):
                print(f"Error: {message}")
                return 1
            print(f"Local store already exists at {local_store}.")
        else:
            print(f"Initializing local store at {local_store}...")
            try:
                self._init_store(target_path)
            except RuntimeError as exc:
                print(f"Error: {exc}")
                return 1

        self.ensure_log_ignored(target_path)
        self.ensure_merge_driver(local_store)
        return self._register_models(local_store)

    def ensure_log_ignored(self, repo_root: Path) -> bool:
        """Ensure the root `.gitignore` of a git repo lists `.deskops.log`, once.

        Creates the file when missing; leaves it untouched when the line is already there.
        Returns True when it wrote.
        """
        if not (repo_root / ".git").exists():
            return False
        gitignore = repo_root / ".gitignore"
        text = gitignore.read_text(encoding="utf-8") if gitignore.exists() else ""
        if any(line.strip() in (".deskops.log", "/.deskops.log") for line in text.splitlines()):
            return False
        if text and not text.endswith("\n"):
            text += "\n"
        gitignore.write_text(text + ".deskops.log\n", encoding="utf-8")
        return True

    def ensure_merge_driver(self, store_path: Path) -> list[str]:
        """Install sldb's git merge driver for the store when its desk is a git repo.

        Idempotent. Outside git, or with an sldb that has no `install_merge_driver`, it does
        nothing; a git failure is reported on stderr and does not break the caller.
        Returns the `.gitattributes` lines and git config keys it wrote.
        """
        try:
            from sldb.api import install_merge_driver
        except ImportError:
            return []
        try:
            inside = subprocess.run(
                ["git", "-C", str(store_path.parent), "rev-parse", "--is-inside-work-tree"],
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError:
            return []
        if inside.returncode != 0 or inside.stdout.strip() != "true":
            return []
        try:
            result = install_merge_driver(store_path)
        except Exception as exc:
            print(f"Warning: could not install the sldb merge driver: {exc}", file=sys.stderr)
            return []
        return [*result.get("attributes", []), *result.get("config", [])]

    def _register_models(self, store_path: Path, *, seed_views: bool = True) -> int:
        """Register the deskops models in the store and build it.

        With the deskops owner store installed (an editable checkout), the store links it as
        ``deskops`` and declares each model with ``origin: deskops``, so sldb inherits it. A
        regular install ships no owner store: registration is then deskops' own sldb package
        (``deskops.core.models.registry.package_declaration``) installed through
        ``sldb.api.install_package`` -- the same path `sldb stores install-package deskops`
        takes -- which declares each model by its ``model_ref``, seeds the packaged views and
        sldb's builtin relation types, and builds. A model the store already declares or
        registers stays as it is (the owner store's own, with their source path). A model
        registered earlier as a copy of the deskops class is converted in place (legacy,
        owner path only).
        """
        from sldb.api import build_store

        try:
            owner = self._deskops_owner_store()
            if owner is None:
                return self._install_package(store_path, seed_views=seed_views)
            else:
                link_state = self._ensure_owner_link(store_path, owner)
                if link_state is None:
                    # The name is already taken by another checkout. sldb cannot replace a
                    # link, so leave this store as it is instead of inheriting from it.
                    print(f"Skipping model registration in {store_path}: '{DESKOPS_STORE_LINK}' is linked elsewhere.")
                    return 0
                if link_state:
                    print(f"Linked {owner} as {DESKOPS_STORE_LINK} in {store_path}.")
                self._convert_copies(store_path)
                wanted = [
                    {"name": name, "model_ref": ref, "origin": DESKOPS_STORE_LINK} for name, ref in MODEL_REFS.items()
                ]
            for name in self._declare_models(store_path, wanted):
                print(f"Inheriting {name} in {store_path}...")

            # The builtin relation types come from sldb, not from deskops: a store that
            # already has the relation models keeps its relation types as they are.
            registered = self._registered_model_entries(store_path)
            if not {"RelationTypeDoc", "RelationDoc"} <= set(registered):
                self._init_relations(store_path)
            build_store(store_path)
        except Exception as exc:
            print(f"Error: {exc}")
            return 1

        return 0

    def _install_package(self, store_path: Path, *, seed_views: bool = True) -> int:
        """Install deskops' package declaration (`install_package`) in the store: models, views, build.

        The store `sldb stores install-package deskops` arms, minus nothing: the same
        registered models, the same seeded views. `seed_views=False` (the global registry)
        installs the models only. Seed conflicts are an error, never a half-written store
        pretending success.
        """
        from sldb.api import install_package

        from deskops.core.models.registry import package_declaration

        print(
            f"No deskops owner store at {Path(package_pythonpath()) / '.sldb'}; registering the models directly "
            f"from the installed package."
        )
        declaration = package_declaration()
        if not seed_views:
            declaration = declaration.model_copy(update={"seeds": []})
        try:
            report = install_package(store_path, declaration)
        except Exception as exc:
            print(f"Error: {exc}")
            return 1
        for name in report.models_added:
            print(f"Registering {name} in {store_path}...")
        if report.seeds_conflicts:
            conflicts = ", ".join(report.seeds_conflicts)
            print(f"Error: seed conflicts installing the deskops package in {store_path}: {conflicts}")
            return 1
        return 0

    def _declare_models(self, store_path: Path, wanted: list[dict[str, str]]) -> list[str]:
        """Add to ``store.yaml`` the models of ``wanted`` it neither declares nor registers; their names."""
        from sldb.api import DeclaredStore

        store = DeclaredStore.at(store_path)
        exists = store.declaration_path().is_file()
        current = store.load_declaration() if exists else store.declare()
        known = {model["name"] for model in current.models} | set(self._registered_model_entries(store_path))
        added = [model for model in wanted if model["name"] not in known]
        if added or not exists:
            # build_store needs the store.yaml: a store without one gets the one its index implies.
            store.save_declaration(current.model_copy(update={"models": [*current.models, *added]}))
        return [model["name"] for model in added]

    def _convert_copies(self, store_path: Path) -> None:
        """A model registered as a copy of the deskops class becomes inherited from the owner,
        keeping its documents and signed contract (``inherit_model``)."""
        entries = self._registered_model_entries(store_path)
        for model_name, model_ref in MODEL_REFS.items():
            entry = entries.get(model_name)
            if entry is None or getattr(entry, "origin", None) or getattr(entry, "model_ref", None) != model_ref:
                continue
            if self.is_local_model_entry(entry, store_path):
                # The store declares this model with a path to its own source.
                continue
            print(f"Inheriting {model_name} in {store_path}...")
            self._inherit_model(model_name, store_path)

    @staticmethod
    def is_local_model_entry(entry: Any, store_path: Path) -> bool:
        """True when `entry` declares a model whose source file lives in the store's own repo."""
        raw = entry.get("path") if isinstance(entry, dict) else getattr(entry, "path", None)
        if not raw:
            return False
        project = store_path.resolve().parent
        path = Path(str(raw))
        if not path.is_absolute():
            path = project / path
        path = path.resolve()
        # A copy registered from another checkout or the installed package points
        # outside this repo; only a source inside the repo makes the model local.
        return path.is_file() and path.is_relative_to(project)

    def _deskops_owner_store(self) -> Path | None:
        owner = Path(package_pythonpath()) / ".sldb"
        return owner if owner.exists() else None

    def _ensure_owner_link(self, store_path: Path, owner: Path) -> bool | None:
        """Link `owner` as `deskops`, repairing a broken link to it.

        Returns True when the link was added or repaired, False when it already points at
        `owner`, and None when the name is linked to a healthy different store (or the
        installed sldb cannot replace a link).
        """
        from sldb.api import store_links

        try:
            existing = next(
                (link for link in store_links(store_path) if link["name"] == DESKOPS_STORE_LINK),
                None,
            )
            if existing is not None:
                target = Path(existing["resolved"])
                if target == owner.resolve():
                    return False
                if existing["status"] != "ok":
                    link_store(store_path, owner, DESKOPS_STORE_LINK, replace=True)
                    print(f"Replaced broken '{DESKOPS_STORE_LINK}' link to {target} with {owner}.")
                    return True
                print(f"Warning: {store_path} already links '{DESKOPS_STORE_LINK}' to {target}, not to {owner}.")
                return None
            link_store(store_path, owner, DESKOPS_STORE_LINK)
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc

        return True

    def _inherit_model(self, model_name: str, store_path: Path) -> None:
        ref = f"{DESKOPS_STORE_LINK}:{model_name}"
        try:
            inherit_model(store_path, ref, pythonpath=self.default_pythonpath())
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc

    def _init_relations(self, store_path: Path) -> None:
        try:
            init_relations(store_path, pythonpath=self.default_pythonpath())
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc

    def _init_store(self, target_path: Path) -> None:
        try:
            init_store(path=target_path)
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc

    def _registered_model_entries(self, store_path: Path) -> dict[str, Any]:
        from sldb.store.io import load_store_index

        try:
            idx = load_store_index(store_path)
            return {m.name: m for m in idx.models}
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc

    def _store_link_names(self, store_path: Path) -> set[str]:
        from sldb.store.io import load_store_index

        try:
            idx = load_store_index(store_path)
            return {link.name for link in idx.stores}
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc

    def _registered_model_names(self, store_path: Path) -> set[str]:
        from sldb.store.io import load_store_index

        try:
            idx = load_store_index(store_path)
            return {m.name for m in idx.models}
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc
