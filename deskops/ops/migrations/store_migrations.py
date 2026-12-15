"""Migrations of a desk's store registration: the old FAQ model name, moved model
contracts, missing tracked documents and the pre-``store.yaml`` tag registry.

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

#: The deskops FAQ model used to be registered with the same name sldb uses for its
#: own model. sldb federates models by name, so the old name must be migrated.
LEGACY_FAQ_MODEL = "FAQDoc"
LEGACY_FAQ_MODEL_REF = "deskops.models:FAQDoc"
FAQ_MODEL = "DeskFAQDoc"
FAQ_MODEL_REF = "deskops.core.models:DeskFAQDoc"


def legacy_tag_registry_pending(root: Path) -> bool:
    """Whether a desk still keeps the pre-``store.yaml`` tag registry file."""
    return (Path(root) / LEGACY_TAG_REGISTRY).is_file()


def legacy_faq_model_pending(entries: dict[str, Any]) -> bool:
    """Whether a store still registers the old deskops FAQ model name."""
    entry = entries.get(LEGACY_FAQ_MODEL)
    return entry is not None and getattr(entry, "model_ref", None) == LEGACY_FAQ_MODEL_REF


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


def migrate_legacy_faq_model(root: Path, *, pythonpath: str | None = None) -> list[str]:
    """Move an existing store from `FAQDoc` to `DeskFAQDoc`, keeping its documents.

    sldb exposes no model rename, so this registers the new name, retracks every
    document the old model owns, and removes the old entry with its document
    records. The Markdown files are never touched, so they stay byte-identical.
    """
    from sldb.api import add_model, remove_model, track_document_file
    from sldb.store.io import load_documents_index, load_models_index

    from deskops.core.paths import package_pythonpath
    from deskops.ops.bootstrap import SLDBBootstrap

    store_dir = root / ".sldb"
    pythonpath = pythonpath or package_pythonpath()
    bootstrap = SLDBBootstrap()
    entries = bootstrap._registered_model_entries(store_dir)
    if not legacy_faq_model_pending(entries):
        return []

    changes: list[str] = []
    if FAQ_MODEL not in entries:
        add_model(store_dir, FAQ_MODEL_REF, pythonpath=pythonpath)
        changes.append(f"registered {FAQ_MODEL}")

    # The old class no longer exists, so its documents are read from the indexes
    # instead of resolving the model reference.
    legacy_entry = entries[LEGACY_FAQ_MODEL]
    legacy_index = load_models_index(root / legacy_entry.models_index)
    old_documents = load_documents_index(root / legacy_index.documents_index).documents
    tracked: set[str] = set()
    new_entry = bootstrap._registered_model_entries(store_dir).get(FAQ_MODEL)
    if new_entry is not None:
        new_index = load_models_index(root / new_entry.models_index)
        tracked = {document.name for document in load_documents_index(root / new_index.documents_index).documents}
    for document in old_documents:
        if document.name in tracked:
            continue
        track_document_file(
            store_dir, FAQ_MODEL, root / document.path, name=document.name, pythonpath=pythonpath, force=True
        )
        changes.append(f"tracked {document.name} as {FAQ_MODEL}")

    remove_model(store_dir, LEGACY_FAQ_MODEL, pythonpath=pythonpath, untrack_documents=True)
    changes.append(f"removed {LEGACY_FAQ_MODEL}")
    return changes
