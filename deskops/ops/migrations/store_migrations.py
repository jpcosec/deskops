"""Migrations of a desk's store registration: moved model contracts, missing
tracked documents and the pre-``store.yaml`` tag registry.

Run by ``deskops desk update`` (see ``deskops.ops.migrations.task_migrations`` for the
task-document migrations); the CLI only calls these and presents the result.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deskops.core.atom_tags import LEGACY_REGISTRY

#: The registry file a desk kept before its namespaces lived in ``store.yaml``;
#: ``desk update --apply`` moves its entries into the declaration and deletes it
#: (the sync itself is ``deskops.core.atom_tags.sync_tag_declaration``).
LEGACY_TAG_REGISTRY = LEGACY_REGISTRY

def legacy_tag_registry_pending(root: Path) -> bool:
    """Whether a desk still keeps the pre-``store.yaml`` tag registry file."""
    return (Path(root) / LEGACY_TAG_REGISTRY).is_file()


def moved_model_contracts(root: Path, entries: dict[str, Any]) -> list[str]:
    """Registered deskops models whose store contract no longer matches this checkout."""
    from sldb.store.hashing import hash_model_contract
    from sldb.store.io import load_models_index

    import deskops.core.models as models

    moved: list[str] = []
    for name, entry in sorted(entries.items()):
        model_ref = getattr(entry, "model_ref", "") or ""
        model_type = getattr(models, name, None)
        models_index = getattr(entry, "models_index", None)
        if (
            not model_ref.startswith(("deskops.core.models:", "deskops.models:"))
            or model_type is None
            or not models_index
        ):
            continue
        try:
            stored = load_models_index(root / models_index).contract_hash
        except Exception:
            continue
        if stored != hash_model_contract(model_type):
            moved.append(name)
    return moved


def missing_tracked_document_names(store_dir: Path, root: Path) -> list[str]:
    """Names of tracked documents whose file is gone, in store order, without duplicates."""
    from sldb.api import check_store

    names: list[str] = []
    for model in (check_store(store_dir, root) or {}).get("models", []):
        for doc in model.get("documents", []):
            if doc.get("note") == "missing":
                name = doc.get("name") or Path(doc.get("path") or "").stem
                if name and name not in names:
                    names.append(name)
    return names
