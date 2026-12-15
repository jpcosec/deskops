"""Creates a desk's local sldb store and registers the deskops models in it, for ``deskops init``/``desk update``."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

from sldb.api import init_store

from deskops.core.models.registry import BASE_MODEL_NAMES, MODEL_REFS  # noqa: F401
from deskops.core.paths import package_pythonpath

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

        Always deskops' own sldb package (``deskops.core.models.registry.package_declaration``)
        installed through ``sldb.api.install_package`` -- the same path
        `sldb stores install-package deskops` takes -- which declares each model by its
        ``model_ref``, seeds the packaged views and sldb's builtin relation types, and builds.
        Never links the owner store of an editable checkout: that link was only a way to
        inherit the models, and as a document link it drags the owner's documents into every
        ``include_linked`` view of the seeded store. A model the store already declares or
        registers stays as it is.
        """
        return self._install_package(store_path, seed_views=seed_views)

    def _install_package(self, store_path: Path, *, seed_views: bool = True) -> int:
        """Install deskops' package declaration (`install_package`) in the store: models, views, build.

        The store `sldb stores install-package deskops` arms, minus nothing: the same
        registered models, the same seeded views. `seed_views=False` (the global registry)
        installs the models only. Seed conflicts are an error, never a half-written store
        pretending success.
        """
        from sldb.api import install_package

        from deskops.core.models.registry import package_declaration

        print("Registering the models directly from the installed package.")
        declaration = keep_legacy_model_refs(package_declaration(), store_path)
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

    def _init_store(self, target_path: Path) -> None:
        try:
            init_store(path=target_path)
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc

    def _registered_model_entries(self, store_path: Path) -> dict[str, Any]:
        from sldb.api import registered_models

        try:
            return {m.name: m for m in registered_models(store_path)}
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc

    def _registered_model_names(self, store_path: Path) -> set[str]:
        from sldb.api import registered_models

        try:
            return {m.name for m in registered_models(store_path)}
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc


#: The model module before the layered package (``deskops/models`` is kept as its alias, see
#: MIGRATE.md); stores declared before the move still name their models through it.
LEGACY_MODEL_MODULE = "deskops.models"


def keep_legacy_model_refs(declaration: Any, store_path: Path) -> Any:
    """The package declaration with each model the store already declares through the legacy
    ``deskops.models:<Name>`` ref kept on that ref.

    Both refs name the same class (the alias module re-exports ``deskops.core.models``), but sldb
    compares refs as text and refuses a redeclaration; a store migrates its refs on its own
    (MIGRATE.md), so until then ``init``/``bootstrap`` install on what it already declares.
    """
    from sldb.api import DeclaredStore

    try:
        current = DeclaredStore.at(store_path).load_declaration().models
    except Exception:  # noqa: BLE001 - no readable declaration: nothing declared to keep
        return declaration
    legacy = {
        entry.get("name"): entry.get("model_ref")
        for entry in current
        if isinstance(entry, dict) and str(entry.get("model_ref", "")).startswith(f"{LEGACY_MODEL_MODULE}:")
    }
    if not legacy:
        return declaration
    models = []
    for model in declaration.models:
        name = model.ref.rpartition(":")[2]
        models.append(model.model_copy(update={"ref": legacy[name]}) if name in legacy else model)
    return declaration.model_copy(update={"models": models})

