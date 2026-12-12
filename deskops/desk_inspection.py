"""What a desk is: classify it, inspect its surfaces against the store, and migrate an old one
(the documents sldb models, the store health read through ``sldb.api.check_store``)."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Literal


from deskops.constants import CURRENT_DESK_FORMAT
from deskops.desk_seed import seed_desk
from deskops.paths import package_pythonpath
from deskops.project_identity import write_or_patch_config


DeskClassification = Literal["absent", "empty", "legacy", "current"]

_MODELED_DESK_TOP_LEVEL_DIRS = {
    "tasks",
    "contexts",
    "rituals",
    "atoms",
    "roles",
    "registry",
    "steps",
    "faq",
}


@dataclass
class DeskInspection:
    classification: DeskClassification
    surface_docs: list[Path]
    missing_surfaces: list[str]
    malformed_surfaces: list[str]
    tracked_surface_docs: set[Path]
    invalid_surface_docs: list[str]
    store_check_message: str | None = None


@dataclass
class DeskMigrationResult:
    adopted: list[str]
    preserved: list[str]
    still_manual: list[str]

    @property
    def changed(self) -> bool:
        return bool(self.adopted)


def ensure_target_directory(path: Path) -> tuple[bool, str | None]:
    if not path.exists():
        return False, f"Error: Path {path} does not exist."
    if not path.is_dir():
        return False, f"Error: Path {path} is not a directory."
    return True, None


def classify_desk(root: Path) -> DeskClassification:
    return inspect_desk(root).classification


def inspect_desk(root: Path) -> DeskInspection:
    desk_dir = root / "desk"
    if not desk_dir.exists():
        return DeskInspection(
            classification="absent",
            surface_docs=[],
            missing_surfaces=["desk/"],
            malformed_surfaces=[],
            tracked_surface_docs=set(),
            invalid_surface_docs=[],
        )

    surface_docs = _surface_docs(desk_dir)
    if not surface_docs:
        return DeskInspection(
            classification="empty",
            surface_docs=[],
            missing_surfaces=[],
            malformed_surfaces=[],
            tracked_surface_docs=set(),
            invalid_surface_docs=[],
        )

    missing_surfaces: list[str] = []
    malformed_surfaces: list[str] = []

    config_path = desk_dir / "config.json"
    if not config_path.exists():
        missing_surfaces.append("desk/config.json")
        return DeskInspection(
            classification="legacy",
            surface_docs=surface_docs,
            missing_surfaces=missing_surfaces,
            malformed_surfaces=malformed_surfaces,
            tracked_surface_docs=set(),
            invalid_surface_docs=[],
        )

    desk_format = _read_declared_desk_format(config_path)
    if desk_format != CURRENT_DESK_FORMAT:
        malformed_surfaces.append(
            f"desk/config.json (versions.desk_format={desk_format!r}; expected {CURRENT_DESK_FORMAT!r})"
        )

    tracked_surface_docs, invalid_surface_docs, store_check_message = _inspect_surface_store_health(root, surface_docs)
    malformed_surfaces.extend(invalid_surface_docs)
    if store_check_message:
        malformed_surfaces.append(store_check_message)

    classification: DeskClassification = "legacy" if malformed_surfaces else "current"
    return DeskInspection(
        classification=classification,
        surface_docs=surface_docs,
        missing_surfaces=missing_surfaces,
        malformed_surfaces=malformed_surfaces,
        tracked_surface_docs=tracked_surface_docs,
        invalid_surface_docs=invalid_surface_docs,
        store_check_message=store_check_message,
    )


def retired_deskops_models(entries: dict[str, object]) -> list[str]:
    """Registered `deskops.models:<Name>` entries whose class this package no longer has.

    A retired model (RoutineDoc and its sibling primitives) has no successor to adopt its
    documents into: every store read fails on the unimportable class, so the desk is stuck
    until the entry leaves the declaration. Only `deskops.models:` references count; a
    desk-local or third-party model this checkout cannot import is its owner's business.
    """
    import deskops.models as deskops_models

    retired: list[str] = []
    for name, entry in sorted(entries.items()):
        model_ref = getattr(entry, "model_ref", "") or ""
        if not model_ref.startswith("deskops.models:"):
            continue
        if getattr(deskops_models, model_ref.split(":", 1)[1], None) is None:
            retired.append(name)
    return retired


def _declared_model_entries(store_dir: Path) -> dict[str, object]:
    """`{name: entry}` of the models `.sldb/store.yaml` declares, read through sldb's
    `StoreDeclaration`; empty when there is no declaration or it cannot be read."""
    from types import SimpleNamespace

    import yaml
    from sldb.api import StoreDeclaration

    path = store_dir / "store.yaml"
    try:
        declaration = StoreDeclaration.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
    except Exception:
        return {}
    return {
        str(m["name"]): SimpleNamespace(name=str(m["name"]), model_ref=str(m.get("model_ref", "")), models_index=None)
        for m in declaration.models
        if m.get("name")
    }


def migrate_retired_deskops_models(root: Path) -> tuple[list[str], list[str]]:
    """Remove retired deskops models from the store declaration, untracking their documents.

    The documents' Markdown files are never touched: they stay on disk, simply untracked.
    Returns (changes, failures); a failure names the model so the caller can report it as
    still_manual instead of aborting the rest of the migration.
    """
    store_dir = root / ".sldb"
    if not store_dir.exists():
        return [], []
    from sldb.api import remove_model
    from sldb.store.io import load_documents_index
    from sldb.store.io import load_models_index

    from deskops.bootstrap import SLDBBootstrap

    bootstrap = SLDBBootstrap()
    try:
        entries = bootstrap._registered_model_entries(store_dir)
    except Exception as exc:
        return [], [f"could not read the store's registered models: {exc}"]
    # sldb skips a declared model whose class no longer imports (`build/model-missing`), so a
    # retired model can be declared without being registered: read the declaration too.
    entries = {**_declared_model_entries(store_dir), **entries}

    pythonpath = package_pythonpath()
    changes: list[str] = []
    failures: list[str] = []
    for name in retired_deskops_models(entries):
        entry = entries[name]
        doc_paths: list[str] = []
        try:
            if not getattr(entry, "models_index", None):
                raise LookupError("declared only")
            models_index = load_models_index(root / entry.models_index)
            doc_paths = [doc.path for doc in load_documents_index(root / models_index.documents_index).documents]
        except Exception:
            doc_paths = []
        try:
            remove_model(store_dir, name, pythonpath=pythonpath, untrack_documents=True)
        except Exception as exc:
            failures.append(f"{name} (retired deskops model; could not remove it: {exc})")
            continue
        if doc_paths:
            changes.append(
                f"removed {name} (retired deskops model; untracked {len(doc_paths)} document(s), files preserved:"
                f" {', '.join(doc_paths)})"
            )
        else:
            changes.append(f"removed {name} (retired deskops model; no documents were tracked)")
    return changes, failures


def migrate_desk(root: Path) -> DeskMigrationResult:
    # First: a store declaring a retired model cannot be read at all, so nothing else in
    # the migration (or any other command) can proceed until the entry is gone.
    adopted, retired_failures = migrate_retired_deskops_models(root)
    before = inspect_desk(root)
    preserved = [str(path.relative_to(root)) for path in before.surface_docs]
    still_manual: list[str] = list(retired_failures)

    result = seed_desk(root)
    adopted.extend(str(path.relative_to(root)) for path in result.created_paths)

    if write_or_patch_config(root) == "updated":
        adopted.append("desk/config.json (patched desk_format)")

    after = inspect_desk(root)
    tracked_after = after.tracked_surface_docs if after.classification in {"legacy", "current"} else set()
    for path in after.surface_docs:
        rel = str(path.relative_to(root))
        if path not in tracked_after:
            still_manual.append(f"{rel} (preserved; manual model conversion or sldb docs track required)")

    for invalid in after.invalid_surface_docs:
        still_manual.append(f"{invalid} (manual SLDB/model repair required)")

    if after.store_check_message:
        still_manual.append(f"{after.store_check_message} (manual SLDB health follow-up)")

    return DeskMigrationResult(
        adopted=_dedupe(adopted),
        preserved=_dedupe(preserved),
        still_manual=_dedupe(still_manual),
    )


def desk_markdown_docs(desk_dir: Path) -> list[Path]:
    return sorted(path for path in desk_dir.rglob("*.md") if path.is_file())


def desk_doc_is_modeled_by_sldb(root: Path, doc_path: Path) -> bool:
    try:
        relative = doc_path.resolve().relative_to((root / "desk").resolve())
    except ValueError:
        return False

    parts = relative.parts
    if not parts:
        return False

    top_level = parts[0]
    if len(parts) == 1 and relative.suffix == ".md":
        return False

    return top_level in _MODELED_DESK_TOP_LEVEL_DIRS


def desk_doc_unmodeled_reason(root: Path, doc_path: Path) -> str | None:
    try:
        relative = doc_path.resolve().relative_to((root / "desk").resolve())
    except ValueError:
        return None

    parts = relative.parts
    if not parts:
        return None

    top_level = parts[0]
    if len(parts) == 1 and relative.suffix == ".md":
        return f"desk/{relative.name} is a top-level desk note intentionally not SLDB-modeled"
    if top_level not in _MODELED_DESK_TOP_LEVEL_DIRS:
        return f"desk/{top_level}/** is intentionally not SLDB-modeled"
    return None


def modeled_desk_markdown_docs(root: Path, desk_dir: Path) -> list[Path]:
    return [path for path in desk_markdown_docs(desk_dir) if desk_doc_is_modeled_by_sldb(root, path)]


def unmodeled_desk_markdown_docs(root: Path, desk_dir: Path) -> list[Path]:
    return [path for path in desk_markdown_docs(desk_dir) if not desk_doc_is_modeled_by_sldb(root, path)]


def _surface_docs(desk_dir: Path) -> list[Path]:
    docs: list[Path] = []
    board = desk_dir / "tasks" / "Board.md"
    if board.exists():
        docs.append(board)

    tasks_dir = desk_dir / "tasks"
    if tasks_dir.exists():
        docs.extend(sorted(path for path in tasks_dir.glob("*.md") if path.name != "Board.md"))

    contexts_dir = desk_dir / "contexts"
    if contexts_dir.exists():
        docs.extend(sorted(path for path in contexts_dir.glob("*.md")))
    return docs


def _read_declared_desk_format(config_path: Path) -> str | None:
    try:
        payload = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    versions = payload.get("versions")
    if not isinstance(versions, dict):
        return None
    desk_format = versions.get("desk_format")
    return desk_format if isinstance(desk_format, str) else None


def _inspect_surface_store_health(root: Path, surface_docs: list[Path]) -> tuple[set[Path], list[str], str | None]:
    store_path = root / ".sldb"
    if not store_path.exists():
        return set(), [], None

    from sldb.api import check_store

    tracked: set[Path] = set()
    invalid: list[str] = []
    tracked_surface_set = {path.resolve() for path in surface_docs}
    try:
        payload: dict[str, object] | None = check_store(store_path, root, pythonpath=package_pythonpath())
    except Exception as exc:
        return tracked, invalid, f"sldb stores check failed: {exc}"

    if payload is not None:
        for model in payload.get("models", []):
            if not isinstance(model, dict):
                continue
            for doc in model.get("documents", []):
                if not isinstance(doc, dict):
                    continue
                doc_path = doc.get("path")
                if not isinstance(doc_path, str):
                    continue
                absolute = (root / doc_path).resolve()
                if absolute not in tracked_surface_set:
                    continue
                tracked.add(absolute)
                # An edited, re-contracted or moved document is an alert, not a malformed
                # surface: it does not make the desk legacy (see deskops.doctor_findings).
                note = doc.get("note")
                if note not in _NOT_MALFORMED_NOTES:
                    invalid.append(f"{doc_path} ({note})")

    return tracked, invalid, None


#: A document the model rejects is broken (`store/doc-invalid`), but it is reported by its own
#: listing (doctor's invalid task findings and sldb's finding), not as a legacy surface.
_NOT_MALFORMED_NOTES = frozenset(
    {"ok", "benign_mutation", "data_mutation", "contract_mutation", "missing", "doc_invalid"}
)


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        ordered.append(item)
    return ordered


# ---------------------------------------------------------------------------
# Desk-local task type registration and legacy task_type migration (GC01).
#
# A desk adds its own task types as `desk/models/*.py` subclasses (DC7); `desk update
# --apply` registers them with `sldb add_model` and `pythonpath` = the desk root. Legacy
# `task_type` strings are then re-tracked under the model their canonical type names
# (TaskDoc precisión 4).
