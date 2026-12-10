from __future__ import annotations

from pathlib import Path
import subprocess
import sys
from typing import Any

from sldb import StructuredNLDoc
from sldb.api import add_model
from sldb.api import inherit_model
from sldb.api import init_relations
from sldb.api import init_store
from sldb.api import link_store
from sldb.api import update_store_indexes

from deskops import models as deskops_models
from deskops.paths import package_pythonpath


DESKOPS_STORE_LINK = "deskops"

#: Base classes that are never registered as models in a store.
BASE_MODEL_NAMES = frozenset({"PrimitiveDoc", "OperationalArtifactDoc"})

#: Every deskops model is inherited from the owner store by name and model ref.
MODEL_REFS = {
    name: f"deskops.models:{name}"
    for name in deskops_models.__all__
    if name not in BASE_MODEL_NAMES
    and isinstance(getattr(deskops_models, name, None), type)
    and issubclass(getattr(deskops_models, name), StructuredNLDoc)
}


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

        result = self._register_models(global_store)
        if result != 0:
            return result

        print("Global deskops model registry is ready.")
        return 0

    def init_local_store(self, target_path: Path) -> int:
        local_store = target_path / ".sldb"
        if local_store.exists():
            from deskops.sldb_layout import old_layout_message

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

    def _register_models(self, store_path: Path) -> int:
        """Link the deskops owner store and inherit the model set from it.

        A model registered here as a copy of the deskops class is converted in place by
        `inherit_model`, keeping its documents and signed contract. A regular (non-editable)
        install ships no owner store, so the models are registered directly from the
        installed package instead.
        """
        try:
            owner = self._deskops_owner_store()
            if owner is None:
                self._register_models_directly(store_path)
            else:
                link_state = self._ensure_owner_link(store_path, owner)
                if link_state is None:
                    # The name is already taken by another checkout. sldb cannot replace a
                    # link, so leave this store as it is instead of inheriting from it.
                    print(
                        f"Skipping model registration in {store_path}: '{DESKOPS_STORE_LINK}' is linked elsewhere."
                    )
                    return 0
                if link_state:
                    print(f"Linked {owner} as {DESKOPS_STORE_LINK} in {store_path}.")

                entries = self._registered_model_entries(store_path)
                for model_name, model_ref in MODEL_REFS.items():
                    entry = entries.get(model_name)
                    if entry is not None:
                        origin = getattr(entry, "origin", None)
                        if origin == DESKOPS_STORE_LINK:
                            continue
                        if origin or getattr(entry, "model_ref", None) != model_ref:
                            continue
                        if self.is_local_model_entry(entry, store_path):
                            # The store declares this model with a path to its own source.
                            # Inheriting would blank that path, so it stays as declared.
                            continue
                    print(f"Inheriting {model_name} in {store_path}...")
                    self._inherit_model(model_name, store_path)

            # The builtin relation types come from sldb, not from deskops: a store that
            # already has the relation models keeps its relation types as they are.
            registered = self._registered_model_entries(store_path)
            if not {"RelationTypeDoc", "RelationDoc"} <= set(registered):
                self._init_relations(store_path)
            self._update_store_indexes(store_path)
        except RuntimeError as exc:
            print(f"Error: {exc}")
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

    def _register_models_directly(self, store_path: Path) -> None:
        """Register the deskops models as copies when no owner store is installed."""
        owner = Path(package_pythonpath()) / ".sldb"
        print(
            f"No deskops owner store at {owner}; registering the models directly from the installed package."
        )
        entries = self._registered_model_entries(store_path)
        for model_name, model_ref in MODEL_REFS.items():
            if model_name in entries:
                continue
            print(f"Registering {model_name} in {store_path}...")
            self._register_model(model_ref, store_path)

    def _register_model(self, model_ref: str, store_path: Path) -> None:
        try:
            add_model(store_path, model_ref, pythonpath=package_pythonpath())
        except Exception as exc:
            raise RuntimeError(str(exc))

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
                    print(
                        f"Replaced broken '{DESKOPS_STORE_LINK}' link to {target} with {owner}."
                    )
                    return True
                print(
                    f"Warning: {store_path} already links '{DESKOPS_STORE_LINK}' to {target}, "
                    f"not to {owner}."
                )
                return None
            link_store(store_path, owner, DESKOPS_STORE_LINK)
        except Exception as exc:
            raise RuntimeError(str(exc))

        return True

    def _inherit_model(self, model_name: str, store_path: Path) -> None:
        ref = f"{DESKOPS_STORE_LINK}:{model_name}"
        try:
            inherit_model(store_path, ref, pythonpath=self.default_pythonpath())
        except Exception as exc:
            raise RuntimeError(str(exc))

    def _init_relations(self, store_path: Path) -> None:
        try:
            init_relations(store_path, pythonpath=self.default_pythonpath())
        except Exception as exc:
            raise RuntimeError(str(exc))

    def _update_store_indexes(self, store_path: Path) -> None:
        try:
            update_store_indexes(store_path, self.default_pythonpath())
        except Exception as exc:
            raise RuntimeError(str(exc))

    def _init_store(self, target_path: Path) -> None:
        try:
            init_store(path=target_path)
        except Exception as exc:
            raise RuntimeError(str(exc))

    def _registered_model_entries(self, store_path: Path) -> dict[str, Any]:
        from sldb.store.io import load_store_index

        try:
            idx = load_store_index(store_path)
            return {m.name: m for m in idx.models}
        except Exception as exc:
            raise RuntimeError(str(exc))


    def _store_link_names(self, store_path: Path) -> set[str]:
        from sldb.store.io import load_store_index

        try:
            idx = load_store_index(store_path)
            return {link.name for link in idx.stores}
        except Exception as exc:
            raise RuntimeError(str(exc))


    def _registered_model_names(self, store_path: Path) -> set[str]:
        from sldb.store.io import load_store_index
        try:
            idx = load_store_index(store_path)
            return {m.name for m in idx.models}
        except Exception as exc:
            raise RuntimeError(str(exc))
