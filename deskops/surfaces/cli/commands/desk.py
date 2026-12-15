"""``deskops desk`` handler: scaffold and update a desk workspace, its rituals and store models."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sldb.api import (
    add_model,
    check_store,
    reindex_model,
    remove_model,
    track_document_file,
    untrack_document,
    update_store_indexes,
)

import deskops.core.models as models
from deskops.core.errors import DeskopsEnvironmentError
from deskops.core.paths import package_pythonpath
from deskops.operations import (
    LEGACY_TAG_REGISTRY,
    MODEL_REFS,
    SLDBBootstrap,
    apply_desk_includes,
    declare_desk_graph,
    declare_renaming_globs,
    desk_seed,
    ensure_target_directory,
    inspect_desk,
    invalid_document_findings,
    legacy_frontmatter_keys,
    legacy_task_states,
    migrate_desk,
    migrate_legacy_frontmatter_keys,
    migrate_legacy_task_states,
    pending_desk_includes,
    pending_local_task_type_models,
    register_local_task_type_models,
    seed_desk,
    sync_tag_declaration,
)

#: The deskops FAQ model used to be registered with the same name sldb uses for its
#: own model. sldb federates models by name, so the old name must be migrated.
LEGACY_FAQ_MODEL = "FAQDoc"
LEGACY_FAQ_MODEL_REF = "deskops.models:FAQDoc"
FAQ_MODEL = "DeskFAQDoc"
FAQ_MODEL_REF = "deskops.core.models:DeskFAQDoc"


def legacy_faq_model_pending(entries: dict[str, Any]) -> bool:
    """Whether a store still registers the old deskops FAQ model name."""
    entry = entries.get(LEGACY_FAQ_MODEL)
    return entry is not None and getattr(entry, "model_ref", None) == LEGACY_FAQ_MODEL_REF


def moved_model_contracts(root: Path, entries: dict[str, Any]) -> list[str]:
    """Registered deskops models whose store contract no longer matches this checkout."""
    from sldb.store.hashing import hash_model_contract
    from sldb.store.io import load_models_index

    moved: list[str] = []
    for name, entry in sorted(entries.items()):
        model_ref = getattr(entry, "model_ref", "") or ""
        model_type = getattr(models, name, None)
        models_index = getattr(entry, "models_index", None)
        if not model_ref.startswith(("deskops.core.models:", "deskops.models:")) or model_type is None or not models_index:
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
    from sldb.store.io import load_documents_index, load_models_index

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


class DeskCLI:
    """Handle desk workspace scaffolding and rituals."""

    def run(self, args: Any) -> int:
        if args.desk_command == "install":
            return self.install(args)
        if args.desk_command == "migrate":
            return self.migrate(args)
        if args.desk_command == "replace":
            return self.replace(args)
        if args.desk_command == "update":
            return self.update(args)
        return 1

    def replace(self, args: Any) -> int:
        from deskops.operations import replace_text

        result = replace_text(
            Path(args.root),
            args.path,
            args.old,
            args.new,
            count=args.count,
        )
        print(f"Replaced {result.replacements} occurrence(s) in {result.path}")
        return 0

    def install(self, args: Any) -> int:
        target_path = Path(args.path).resolve()
        ok, error = ensure_target_directory(target_path)
        if not ok:
            print(error)
            return 1

        desk_dir = target_path / "desk"
        print(f"Scaffolding local desk at {desk_dir}...")
        result = seed_desk(target_path)
        for path in result.created_paths:
            print(f"Wrote {path}")
        for path in result.rewritten_paths:
            print(f"Rewrote {path}")

        if (target_path / ".sldb").exists():
            from deskops.operations import write_lifecycle_graph

            for change in write_lifecycle_graph(target_path, seeder=desk_seed):
                print(f"Lifecycle graph: {change}")
        else:
            print(
                "No .sldb store yet: run 'deskops init' to create it and the lifecycle graph that 'deskops advance' "
                "reads."
            )
        print("Scaffold complete.")
        print("Register the repo separately with 'deskops repo register ...' when you are ready.")
        return 0

    def migrate(self, args: Any) -> int:
        target_path = Path(args.root).resolve()
        ok, error = ensure_target_directory(target_path)
        if not ok:
            print(error)
            return 1

        result = migrate_desk(target_path)
        print(f"Desk migration report for {target_path}:")

        print("Adopted:")
        if result.adopted:
            for item in result.adopted:
                print(f"- {item}")
        else:
            print("- none")

        print("Preserved:")
        if result.preserved:
            for item in result.preserved:
                print(f"- {item}")
        else:
            print("- none")

        print("Still manual:")
        if result.still_manual:
            for item in result.still_manual:
                print(f"- {item}")
        else:
            print("- none")

        return 0

    def update(self, args: Any) -> int:  # noqa: C901  funcion legada compleja
        root = Path(args.root).resolve()
        apply = getattr(args, "apply", False)

        desk_dir = root / "desk"
        store_dir = root / ".sldb"

        from deskops.operations import lifecycle

        if getattr(args, "only", None) == "lifecycle":
            # Only the lifecycle seeds: the same piece ``deskops init`` writes
            # (``lifecycle.write_lifecycle_graph``), without the contract re-signing, legacy
            # task migrations and untracking the full ``--apply`` below would do. This is
            # the migration step the alternative-close warning names for desks seeded
            # before those edges were declared.
            if not store_dir.is_dir():
                print(
                    "No .sldb store yet: run 'deskops init' to create it and the lifecycle "
                    "graph that 'deskops advance' reads."
                )
                return 1
            if not apply:
                print(f"Lifecycle seeds are written with: deskops desk update --apply --only lifecycle --root {root}")
                return 1
            changes = lifecycle.write_lifecycle_graph(root, seeder=desk_seed)
            for change in changes:
                print(f"Lifecycle graph: {change}")
            if not changes:
                print("Lifecycle graph is up to date.")
            return 0

        inspection = inspect_desk(root)

        if apply and store_dir.exists():
            for change in SLDBBootstrap().ensure_merge_driver(store_dir):
                print(f"Installed sldb merge driver: {change}")

        # Tasks with a pre-CC31 lifecycle state: the model rejects them, and sldb with them every
        # other read of the store, so --apply migrates them first, from the frontmatter (d1).
        if apply and desk_dir.exists():
            migrated_lines, invalid_tasks = migrate_legacy_task_states(root)
            if migrated_lines:
                print("Migrating legacy task states...")
                for line in migrated_lines:
                    print(f"- {line}")
            legacy_pending: list = []
            invalid_tasks += legacy_task_states(root)[1]
            # Frontmatter keys TaskDoc does not declare (checklists, routine): every model write
            # refuses to erase them, so --apply removes them and prints each previous value.
            removed_lines, unremoved = migrate_legacy_frontmatter_keys(root)
            if removed_lines:
                print("Removing legacy task frontmatter keys...")
                for line in removed_lines:
                    print(f"- {line}")
            invalid_tasks += unremoved
            invalid_tasks.sort(key=lambda state: state.rel)
            legacy_keys_pending: list = []
        else:
            legacy_pending, invalid_tasks = legacy_task_states(root) if desk_dir.exists() else ([], [])
            legacy_keys_pending = legacy_frontmatter_keys(root) if desk_dir.exists() else []

        missing_desk_files: list[str] = []
        if inspection.classification == "absent":
            missing_desk_files.append("desk/")
        elif desk_dir.exists():
            if not (desk_dir / "tasks" / "Board.md").exists():
                missing_desk_files.append("desk/tasks/Board.md")
            if not (desk_dir / "drawer").exists():
                missing_desk_files.append("desk/drawer/")
            if not (desk_dir / "rituals" / "phase.md").exists():
                missing_desk_files.append("desk/rituals/phase.md")
            if not (desk_dir / "runtimes" / "runtime-pi-deepseek-flash.md").exists():
                missing_desk_files.append("desk/runtimes/runtime-pi-deepseek-flash.md")

        # The lifecycle graph's documents are managed seeds: a desk's copy that differs from the
        # package's is rewritten. A missing one is written with the rest of the scaffold.
        scaffold_plan = seed_desk(root, apply=False, restore_managed=True) if desk_dir.exists() else None
        lifecycle_rewrites = (
            [path.relative_to(root).as_posix() for path in scaffold_plan.rewritten_paths] if scaffold_plan else []
        )
        lifecycle_missing = bool(scaffold_plan) and any(
            path.relative_to(root).as_posix().startswith("desk/lifecycle/") for path in scaffold_plan.created_paths
        )
        # Edges the package renamed (e.g. task_activates) that a desk seeded earlier still
        # carries next to the new seeds: --apply retires them, or advance keeps taking the old
        # edge and fails asking for another desk update.
        stale_lifecycle = lifecycle.stale_renamed_lifecycle_edges(root) if desk_dir.exists() else []
        # Local copies of lifecycle rules the linked package store applies: --apply retires
        # them (the store may be created by this same --apply, so the apply step recomputes).
        retire_rules = lifecycle.local_lifecycle_rules_to_retire(root) if desk_dir.exists() else []

        bootstrap = SLDBBootstrap()
        registered_entries: dict[str, Any] = {}
        if store_dir.exists():
            try:
                registered_entries = bootstrap._registered_model_entries(store_dir)
            except Exception:
                pass

        legacy_faq_pending = legacy_faq_model_pending(registered_entries)
        if legacy_faq_pending and apply:
            print(f"Migrating the deskops FAQ model from {LEGACY_FAQ_MODEL} to {FAQ_MODEL}...")
            try:
                for change in migrate_legacy_faq_model(root):
                    print(f"- {change}")
                registered_entries = bootstrap._registered_model_entries(store_dir)
            except Exception as exc:
                print(f"Error: {exc}")
                return 1
            legacy_faq_pending = False

        # A tracked document whose file is gone (e.g. inbox notes removed in git) must stop
        # being tracked before any contract re-extraction below: reindexing its model reads
        # every tracked document and would fail with FileNotFoundError on every run.
        if apply and store_dir.exists():
            pythonpath = package_pythonpath()
            try:
                missing_names = missing_tracked_document_names(store_dir, root)
            except Exception:
                missing_names = []  # the full store check below reports it properly
            for name in missing_names:
                try:
                    untrack_document(store_dir, name, pythonpath=pythonpath)
                    print(f"Untracked {name}: its file is gone.")
                except Exception as e:
                    print(f"Failed to untrack {name}: {e}")
            if missing_names:
                try:
                    registered_entries = bootstrap._registered_model_entries(store_dir)
                except Exception:
                    pass

        moved_contracts = moved_model_contracts(root, registered_entries) if store_dir.exists() else []
        if moved_contracts and apply:
            pythonpath = package_pythonpath()
            for model_name in moved_contracts:
                print(f"Updating the {model_name} contract...")
                try:
                    reindex_model(store_dir, model_name, pythonpath)
                except Exception as exc:
                    print(f"Error: could not update the {model_name} contract: {exc}")
                    return 1
                print(f"Updated {model_name} contract.")
            registered_entries = bootstrap._registered_model_entries(store_dir)
            moved_contracts = moved_model_contracts(root, registered_entries)

        # Directly registered models are the expected state: `deskops init` seeds every
        # store through `install_package` (no owner link to inherit from), editable or not.
        unregistered_models = [name for name in MODEL_REFS if name not in registered_entries]

        invalid_docs: list[str] = []
        missing_docs: list[str] = []
        store_invalid_docs: list[tuple[str, str]] = []
        all_store_invalid_docs: list[tuple[str, str]] = []
        missing_store = not store_dir.exists()
        if not missing_store:
            try:
                payload = check_store(store_dir, root)
            except Exception as exc:
                raise DeskopsEnvironmentError(f"Could not check the store {store_dir}: {exc}") from exc
            for model in (payload or {}).get("models", []):
                for doc in model.get("documents", []):
                    doc_path = doc.get("path")
                    if not doc_path:
                        continue
                    if doc.get("note") not in ("ok", "doc_invalid"):
                        invalid_docs.append(f"{doc_path} ({doc.get('note')})")
                        if doc.get("note") == "missing":
                            missing_docs.append(doc.get("name") or Path(doc_path).stem)
            # The documents sldb names as store/doc-invalid, except the invalid tasks the
            # frontmatter listing above already reports (g3).
            reported_tasks = {state.rel for state in [*legacy_pending, *invalid_tasks]}
            all_store_invalid_docs = invalid_document_findings(payload or {})
            store_invalid_docs = [(rel, what) for rel, what in all_store_invalid_docs if rel not in reported_tasks]

        # The desk documents the package's declared includes name and the store does not
        # track yet, each with its declared model (deskops/data/desk_declaration.yaml).
        untracked_docs = pending_desk_includes(root) if desk_dir.exists() else []

        # The store declares the desk's tag namespaces for sldb's tag family; a legacy
        # desk/atoms/tag-namespaces.yaml moves into it (deskops.atom_tags.sync_tag_declaration).
        tag_declaration_pending = desk_dir.exists() and not missing_store and sync_tag_declaration(root, apply=False)
        # The store declares the desk's graph (``project_graph``) as the package does.
        graph_declaration_pending = desk_dir.exists() and not missing_store and declare_desk_graph(root, apply=False)
        # The package's renaming globs (the drawer's drawer-<stem>) live in store.yaml too.
        renaming_globs_pending = desk_dir.exists() and not missing_store and declare_renaming_globs(root, apply=False)

        pending_local_types = pending_local_task_type_models(root)

        if (
            not lifecycle_rewrites
            and not stale_lifecycle
            and not retire_rules
            and not legacy_faq_pending
            and not missing_store
            and not missing_desk_files
            and not unregistered_models
            and not untracked_docs
            and not invalid_docs
            and not store_invalid_docs
            and not moved_contracts
            and not pending_local_types
            and not legacy_pending
            and not legacy_keys_pending
            and not invalid_tasks
            and not tag_declaration_pending
            and not graph_declaration_pending
            and not renaming_globs_pending
        ):
            print("Desk is up to date.")
            return 0

        print("Desk divergence report:")
        if missing_store:
            print("- Missing store: .sldb")
        if legacy_faq_pending:
            print(f"- Legacy FAQ model: {LEGACY_FAQ_MODEL} ({LEGACY_FAQ_MODEL_REF}) should be {FAQ_MODEL}.")
        if moved_contracts:
            print(f"- Moved model contracts: {', '.join(moved_contracts)}")
        if lifecycle_rewrites:
            print(f"- Lifecycle documents to rewrite: {', '.join(lifecycle_rewrites)}")
        if stale_lifecycle:
            print(f"- Renamed lifecycle edges to retire: {', '.join(stale_lifecycle)}")
        if retire_rules:
            print(f"- Lifecycle rule copies applied from the linked store to retire: {', '.join(retire_rules)}")
        if missing_desk_files:
            print(f"- Missing desk structure: {', '.join(missing_desk_files)}")
        if unregistered_models:
            print(f"- Unregistered models: {', '.join(unregistered_models)}")
        if untracked_docs:
            print(f"- Untracked desk documents: {', '.join(path for _model, path in untracked_docs)}")
        if tag_declaration_pending:
            print(
                "- Tag namespace declaration: .sldb/store.yaml is not up to date (or desk/atoms/tag-namespaces.yaml "
                "is still there)"
            )
        if graph_declaration_pending:
            print("- Desk graph declaration: .sldb/store.yaml differs from the package's project_graph")
        if renaming_globs_pending:
            print("- Include declaration: .sldb/store.yaml lacks the package's renaming globs (drawer-<stem>)")
        if pending_local_types:
            print(f"- Unregistered desk-local task types: {', '.join(pending_local_types)}")
        if invalid_docs:
            print(f"- Stale document hashes: {', '.join(invalid_docs)}")
        if store_invalid_docs:
            print(f"- Invalid documents (not written): {len(store_invalid_docs)} document(s)")
            for rel, what in store_invalid_docs:
                print(f"  - {rel}: {what}")
        if legacy_pending:
            print(f"- Legacy task states to migrate: {len(legacy_pending)} task(s)")
            for state in legacy_pending:
                for line in state.migration_lines():
                    print(f"  - {line}")
        if legacy_keys_pending:
            print(f"- Legacy task frontmatter keys to remove: {len(legacy_keys_pending)} key(s)")
            for item in legacy_keys_pending:
                print(f"  - {item.pending_line()}")
        if invalid_tasks:
            print(f"- Invalid task documents (not written): {len(invalid_tasks)} task(s)")
            for state in invalid_tasks:
                print(f"  - {state.finding()}")
        if not apply:
            print("\nRun with --apply to repair these issues.")
            return 1

        print("\nApplying repairs...")

        if stale_lifecycle:
            for change in lifecycle.retire_stale_renamed_lifecycle_edges(root):
                print(f"Lifecycle graph: {change}")

        if missing_desk_files or lifecycle_rewrites or lifecycle_missing:
            scaffold = seed_desk(root, restore_managed=True)
            if missing_desk_files:
                print("Scaffolded missing desk structure.")
            for change in lifecycle.seed_changes(root, scaffold):
                print(f"Lifecycle graph: {change}")

        failed = False
        if unregistered_models:
            if bootstrap.init_local_store(root) == 0:
                print("Registered missing models.")
            else:
                print(
                    "Error: could not register the missing models (sldb rejects a tracked document; see the report "
                    "above)."
                )
                failed = True

        try:
            for change in register_local_task_type_models(root):
                print(f"- {change}")
        except Exception as exc:
            print(f"Error: {exc}")
            return 1

        # Always: a store this --apply just created has no declaration yet (idempotent).
        legacy_tags = (root / LEGACY_TAG_REGISTRY).is_file()
        try:
            declared_tags = sync_tag_declaration(root)
        except Exception as exc:
            print(f"Error: could not declare the tag namespaces: {exc}")
            return 1
        if declared_tags:
            print("Declared the tag namespaces in .sldb/store.yaml.")
        if declared_tags and legacy_tags:
            print(
                f"Moved {LEGACY_TAG_REGISTRY.as_posix()} into .sldb/store.yaml (tag_namespaces) and deleted it: "
                "commit the deletion; a restored copy is moved again by the next update."
            )
        if declare_desk_graph(root):
            print("Declared the desk graph (project_graph) in .sldb/store.yaml.")
        if declare_renaming_globs(root):
            print("Declared the package's renaming globs in .sldb/store.yaml.")

        # Copies of lifecycle rules the linked store applies go before tracking anything:
        # a store this --apply just created linked the package store above, so recompute.
        for change in lifecycle.retire_local_lifecycle_rules(root):
            print(f"Lifecycle graph: {change}")

        # Recomputed: the scaffold may have written declared documents (the lifecycle graph).
        untracked_docs = pending_desk_includes(root) if desk_dir.exists() and store_dir.exists() else []
        if untracked_docs:
            declared_models = {path: model_name for model_name, path in untracked_docs}
            try:
                lifecycle.ensure_rule_model(root)
                tracked_paths = apply_desk_includes(root)
            except Exception as exc:
                # apply_includes tracks in order and stops at the first document sldb rejects, so
                # the first one still pending is the one the rule (named in ``exc``) refused.
                try:
                    refused = next(iter(pending_desk_includes(root)), None)
                except Exception:
                    refused = None
                where = f" ({refused[1]})" if refused else ""
                print(f"Error: could not track the declared desk documents{where}: {exc}")
                return 1
            for path in tracked_paths:
                model_name = declared_models.get(path, "its declared model")
                line = lifecycle.tracked_line(model_name, path)
                print(f"Lifecycle graph: {line}" if line else f"Tracked {path} as {model_name}.")

        if missing_docs:
            # A tracked document whose file is gone must be untracked, not
            # re-indexed: the store would keep describing something that is not there.
            pythonpath = package_pythonpath()
            for name in missing_docs:
                try:
                    untrack_document(root / ".sldb", name, pythonpath=pythonpath)
                    print(f"Untracked {name}: its file is gone.")
                except Exception as e:
                    print(f"Failed to untrack {name}: {e}")

        if invalid_docs or all_store_invalid_docs:
            pythonpath = package_pythonpath()
            update_store_indexes(root / ".sldb", pythonpath, wait=False)
            print("Updated store derived indexes.")

        # Exit 1 while a task or another document needs its owner's decision or a repair could not
        # run (the same as the dry-run, which exits 1 with any divergence).
        return 1 if invalid_tasks or store_invalid_docs or failed else 0
