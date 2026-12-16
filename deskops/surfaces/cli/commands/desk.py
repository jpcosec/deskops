"""``deskops desk`` handler: scaffold and update a desk workspace, its rituals and store models."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sldb.api import (
    check_store,
    reindex_model,
    untrack_document,
    update_store_indexes,
)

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
    legacy_tag_registry_pending,
    legacy_task_states,
    migrate_desk,
    migrate_legacy_frontmatter_keys,
    migrate_legacy_task_states,
    missing_tracked_document_names,
    moved_model_contracts,
    pending_desk_includes,
    pending_local_task_type_models,
    register_local_task_type_models,
    seed_desk,
    sync_tag_declaration,
)


@dataclass
class _UpdateContext:
    """Everything one ``desk update`` run carries between its phases (parameter object)."""

    root: Path
    apply: bool
    desk_dir: Path
    store_dir: Path
    lifecycle: Any = None
    inspection: Any = None
    bootstrap: Any = None
    registered_entries: dict[str, Any] = field(default_factory=dict)
    legacy_pending: list[Any] = field(default_factory=list)
    invalid_tasks: list[Any] = field(default_factory=list)
    legacy_keys_pending: list[Any] = field(default_factory=list)
    missing_desk_files: list[str] = field(default_factory=list)
    lifecycle_rewrites: list[str] = field(default_factory=list)
    lifecycle_missing: bool = False
    stale_lifecycle: list[Any] = field(default_factory=list)
    retire_rules: list[Any] = field(default_factory=list)
    legacy_faq_pending: bool = False
    moved_contracts: list[str] = field(default_factory=list)
    unregistered_models: list[str] = field(default_factory=list)
    invalid_docs: list[str] = field(default_factory=list)
    missing_docs: list[str] = field(default_factory=list)
    store_invalid_docs: list[tuple[str, str]] = field(default_factory=list)
    all_store_invalid_docs: list[tuple[str, str]] = field(default_factory=list)
    missing_store: bool = False
    untracked_docs: list[Any] = field(default_factory=list)
    tag_declaration_pending: bool = False
    graph_declaration_pending: bool = False
    renaming_globs_pending: bool = False
    pending_local_types: list[str] = field(default_factory=list)
    failed: bool = False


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

    def update(self, args: Any) -> int:
        from deskops.operations import lifecycle

        ctx = _UpdateContext(
            root=Path(args.root).resolve(),
            apply=getattr(args, "apply", False),
            desk_dir=Path(args.root).resolve() / "desk",
            store_dir=Path(args.root).resolve() / ".sldb",
            lifecycle=lifecycle,
        )
        if getattr(args, "only", None) == "lifecycle":
            return self._update_lifecycle_only(ctx)
        ctx.inspection = inspect_desk(ctx.root)
        self._update_merge_driver(ctx)
        self._update_legacy_states(ctx)
        self._update_missing_desk_files(ctx)
        self._update_lifecycle_plan(ctx)
        ctx.bootstrap = SLDBBootstrap()
        self._update_registered_entries(ctx)
        self._update_untrack_missing(ctx)
        moved_error = self._update_moved_contracts(ctx)
        if moved_error is not None:
            return moved_error
        ctx.unregistered_models = [name for name in MODEL_REFS if name not in ctx.registered_entries]
        self._update_store_check(ctx)
        self._update_pending_declarations(ctx)
        if self._update_is_clean(ctx):
            print("Desk is up to date.")
            return 0
        self._print_divergence_report(ctx)
        if not ctx.apply:
            print("\nRun with --apply to repair these issues.")
            return 1
        print("\nApplying repairs...")
        return self._apply_desk_repairs(ctx)

    def _update_lifecycle_only(self, ctx: _UpdateContext) -> int:
        # Only the lifecycle seeds: the same piece ``deskops init`` writes
        # (``lifecycle.write_lifecycle_graph``), without the contract re-signing, legacy
        # task migrations and untracking the full ``--apply`` below would do. This is
        # the migration step the alternative-close warning names for desks seeded
        # before those edges were declared.
        if not ctx.store_dir.is_dir():
            print(
                "No .sldb store yet: run 'deskops init' to create it and the lifecycle "
                "graph that 'deskops advance' reads."
            )
            return 1
        if not ctx.apply:
            print(f"Lifecycle seeds are written with: deskops desk update --apply --only lifecycle --root {ctx.root}")
            return 1
        changes = ctx.lifecycle.write_lifecycle_graph(ctx.root, seeder=desk_seed)
        for change in changes:
            print(f"Lifecycle graph: {change}")
        if not changes:
            print("Lifecycle graph is up to date.")
        return 0

    @staticmethod
    def _update_merge_driver(ctx: _UpdateContext) -> None:
        if ctx.apply and ctx.store_dir.exists():
            for change in SLDBBootstrap().ensure_merge_driver(ctx.store_dir):
                print(f"Installed sldb merge driver: {change}")

    @staticmethod
    def _update_legacy_states(ctx: _UpdateContext) -> None:
        # Tasks with a pre-CC31 lifecycle state: the model rejects them, and sldb with them every
        # other read of the store, so --apply migrates them first, from the frontmatter (d1).
        if ctx.apply and ctx.desk_dir.exists():
            migrated_lines, ctx.invalid_tasks = migrate_legacy_task_states(ctx.root)
            if migrated_lines:
                print("Migrating legacy task states...")
                for line in migrated_lines:
                    print(f"- {line}")
            ctx.legacy_pending = []
            ctx.invalid_tasks += legacy_task_states(ctx.root)[1]
            # Frontmatter keys TaskDoc does not declare (checklists, routine): every model write
            # refuses to erase them, so --apply removes them and prints each previous value.
            removed_lines, unremoved = migrate_legacy_frontmatter_keys(ctx.root)
            if removed_lines:
                print("Removing legacy task frontmatter keys...")
                for line in removed_lines:
                    print(f"- {line}")
            ctx.invalid_tasks += unremoved
            ctx.invalid_tasks.sort(key=lambda state: state.rel)
            ctx.legacy_keys_pending = []
        else:
            ctx.legacy_pending, ctx.invalid_tasks = legacy_task_states(ctx.root) if ctx.desk_dir.exists() else ([], [])
            ctx.legacy_keys_pending = legacy_frontmatter_keys(ctx.root) if ctx.desk_dir.exists() else []

    @staticmethod
    def _update_missing_desk_files(ctx: _UpdateContext) -> None:
        if ctx.inspection.classification == "absent":
            ctx.missing_desk_files = ["desk/"]
        elif ctx.desk_dir.exists():
            checks = (
                ("tasks/Board.md", "desk/tasks/Board.md"),
                ("drawer", "desk/drawer/"),
                ("rituals/phase.md", "desk/rituals/phase.md"),
                ("runtimes/runtime-pi-deepseek-flash.md", "desk/runtimes/runtime-pi-deepseek-flash.md"),
            )
            ctx.missing_desk_files = [label for rel, label in checks if not (ctx.desk_dir / rel).exists()]

    @staticmethod
    def _update_lifecycle_plan(ctx: _UpdateContext) -> None:
        # The lifecycle graph's documents are managed seeds: a desk's copy that differs from the
        # package's is rewritten. A missing one is written with the rest of the scaffold.
        scaffold_plan = seed_desk(ctx.root, apply=False, restore_managed=True) if ctx.desk_dir.exists() else None
        ctx.lifecycle_rewrites = (
            [path.relative_to(ctx.root).as_posix() for path in scaffold_plan.rewritten_paths] if scaffold_plan else []
        )
        ctx.lifecycle_missing = bool(scaffold_plan) and any(
            path.relative_to(ctx.root).as_posix().startswith("desk/lifecycle/") for path in scaffold_plan.created_paths
        )
        # Edges the package renamed (e.g. task_activates) that a desk seeded earlier still
        # carries next to the new seeds: --apply retires them, or advance keeps taking the old
        # edge and fails asking for another desk update.
        ctx.stale_lifecycle = ctx.lifecycle.stale_renamed_lifecycle_edges(ctx.root) if ctx.desk_dir.exists() else []
        # Local copies of lifecycle rules the linked package store applies: --apply retires
        # them (the store may be created by this same --apply, so the apply step recomputes).
        ctx.retire_rules = ctx.lifecycle.local_lifecycle_rules_to_retire(ctx.root) if ctx.desk_dir.exists() else []

    @staticmethod
    def _update_registered_entries(ctx: _UpdateContext) -> None:
        if ctx.store_dir.exists():
            try:
                ctx.registered_entries = ctx.bootstrap._registered_model_entries(ctx.store_dir)
            except Exception:
                pass
        # The old deskops FAQ model name (`FAQDoc` from `deskops.models`) is no longer
        # migrated here: sldb does not expose the loaders that migration needed, so an
        # old store is rebuilt with `sldb stores build` (see MIGRATE.md).
        legacy_faq_entry = ctx.registered_entries.get("FAQDoc")
        ctx.legacy_faq_pending = legacy_faq_entry is not None and getattr(legacy_faq_entry, "model_ref", None) == (
            "deskops.models:FAQDoc"
        )

    @staticmethod
    def _update_untrack_missing(ctx: _UpdateContext) -> None:
        # A tracked document whose file is gone (e.g. inbox notes removed in git) must stop
        # being tracked before any contract re-extraction below: reindexing its model reads
        # every tracked document and would fail with FileNotFoundError on every run.
        if not (ctx.apply and ctx.store_dir.exists()):
            return
        pythonpath = package_pythonpath()
        try:
            missing_names = missing_tracked_document_names(ctx.store_dir, ctx.root)
        except Exception:
            missing_names = []  # the full store check below reports it properly
        DeskCLI._untrack_missing_names(ctx.store_dir, missing_names, pythonpath)
        if missing_names:
            try:
                ctx.registered_entries = ctx.bootstrap._registered_model_entries(ctx.store_dir)
            except Exception:
                pass

    @staticmethod
    def _untrack_missing_names(store_dir: Path, names: Any, pythonpath: Any) -> None:
        for name in names:
            try:
                untrack_document(store_dir, name, pythonpath=pythonpath)
                print(f"Untracked {name}: its file is gone.")
            except Exception as e:
                print(f"Failed to untrack {name}: {e}")

    @staticmethod
    def _update_moved_contracts(ctx: _UpdateContext) -> int | None:
        """Reindex moved contracts under --apply; return 1 (already printed) on failure."""
        ctx.moved_contracts = moved_model_contracts(ctx.root, ctx.registered_entries) if ctx.store_dir.exists() else []
        if not (ctx.moved_contracts and ctx.apply):
            return None
        pythonpath = package_pythonpath()
        for model_name in ctx.moved_contracts:
            print(f"Updating the {model_name} contract...")
            try:
                reindex_model(ctx.store_dir, model_name, pythonpath)
            except Exception as exc:
                print(f"Error: could not update the {model_name} contract: {exc}")
                return 1
            print(f"Updated {model_name} contract.")
        ctx.registered_entries = ctx.bootstrap._registered_model_entries(ctx.store_dir)
        ctx.moved_contracts = moved_model_contracts(ctx.root, ctx.registered_entries)
        return None

    @staticmethod
    def _update_store_check(ctx: _UpdateContext) -> None:
        ctx.missing_store = not ctx.store_dir.exists()
        if ctx.missing_store:
            return
        try:
            payload = check_store(ctx.store_dir, ctx.root)
        except Exception as exc:
            raise DeskopsEnvironmentError(f"Could not check the store {ctx.store_dir}: {exc}") from exc
        for model in (payload or {}).get("models", []):
            for doc in model.get("documents", []):
                DeskCLI._collect_store_doc(ctx, doc)
        # The documents sldb names as store/doc-invalid, except the invalid tasks the
        # frontmatter listing above already reports (g3).
        reported_tasks = {state.rel for state in [*ctx.legacy_pending, *ctx.invalid_tasks]}
        ctx.all_store_invalid_docs = invalid_document_findings(payload or {})
        ctx.store_invalid_docs = [(rel, what) for rel, what in ctx.all_store_invalid_docs if rel not in reported_tasks]

    @staticmethod
    def _collect_store_doc(ctx: _UpdateContext, doc: dict[str, Any]) -> None:
        doc_path = doc.get("path")
        if not doc_path:
            return
        if doc.get("note") in ("ok", "doc_invalid"):
            return
        ctx.invalid_docs.append(f"{doc_path} ({doc.get('note')})")
        if doc.get("note") == "missing":
            ctx.missing_docs.append(doc.get("name") or Path(doc_path).stem)

    @staticmethod
    def _update_pending_declarations(ctx: _UpdateContext) -> None:
        # The desk documents the package's declared includes name and the store does not
        # track yet, each with its declared model (deskops/data/desk_declaration.yaml).
        ctx.untracked_docs = pending_desk_includes(ctx.root) if ctx.desk_dir.exists() else []
        # The store declares the desk's tag namespaces for sldb's tag family; a legacy
        # desk/atoms/tag-namespaces.yaml is merged into it and kept (deskops.core.atom_tags.sync_tag_declaration).
        ctx.tag_declaration_pending = bool(
            ctx.desk_dir.exists() and not ctx.missing_store and sync_tag_declaration(ctx.root, apply=False)
        )
        # The store declares the desk's graph (``project_graph``) as the package does.
        ctx.graph_declaration_pending = bool(
            ctx.desk_dir.exists() and not ctx.missing_store and declare_desk_graph(ctx.root, apply=False)
        )
        # The package's renaming globs (the drawer's drawer-<stem>) live in store.yaml too.
        ctx.renaming_globs_pending = bool(
            ctx.desk_dir.exists() and not ctx.missing_store and declare_renaming_globs(ctx.root, apply=False)
        )
        ctx.pending_local_types = pending_local_task_type_models(ctx.root)

    @staticmethod
    def _update_is_clean(ctx: _UpdateContext) -> bool:
        return not any(
            (
                ctx.lifecycle_rewrites,
                ctx.stale_lifecycle,
                ctx.retire_rules,
                ctx.legacy_faq_pending,
                ctx.missing_store,
                ctx.missing_desk_files,
                ctx.unregistered_models,
                ctx.untracked_docs,
                ctx.invalid_docs,
                ctx.store_invalid_docs,
                ctx.moved_contracts,
                ctx.pending_local_types,
                ctx.legacy_pending,
                ctx.legacy_keys_pending,
                ctx.invalid_tasks,
                ctx.tag_declaration_pending,
                ctx.graph_declaration_pending,
                ctx.renaming_globs_pending,
            )
        )

    def _print_divergence_report(self, ctx: _UpdateContext) -> None:
        print("Desk divergence report:")
        self._print_divergence_store(ctx)
        self._print_divergence_models(ctx)
        self._print_divergence_invalid(ctx)

    @staticmethod
    def _print_divergence_store(ctx: _UpdateContext) -> None:
        if ctx.missing_store:
            print("- Missing store: .sldb")
        if ctx.legacy_faq_pending:
            print(
                "- Legacy FAQ model: FAQDoc (deskops.models:FAQDoc) should be DeskFAQDoc. "
                "Run `sldb stores build --store .sldb` to rebuild the store."
            )
        if ctx.moved_contracts:
            print(f"- Moved model contracts: {', '.join(ctx.moved_contracts)}")
        if ctx.lifecycle_rewrites:
            print(f"- Lifecycle documents to rewrite: {', '.join(ctx.lifecycle_rewrites)}")
        if ctx.stale_lifecycle:
            print(f"- Renamed lifecycle edges to retire: {', '.join(ctx.stale_lifecycle)}")
        if ctx.retire_rules:
            print(f"- Lifecycle rule copies applied from the linked store to retire: {', '.join(ctx.retire_rules)}")
        if ctx.missing_desk_files:
            print(f"- Missing desk structure: {', '.join(ctx.missing_desk_files)}")

    @staticmethod
    def _print_divergence_models(ctx: _UpdateContext) -> None:
        if ctx.unregistered_models:
            print(f"- Unregistered models: {', '.join(ctx.unregistered_models)}")
        if ctx.untracked_docs:
            print(f"- Untracked desk documents: {', '.join(path for _model, path in ctx.untracked_docs)}")
        if ctx.tag_declaration_pending:
            print(
                "- Tag namespace declaration: .sldb/store.yaml is not up to date (a legacy "
                "desk/atoms/tag-namespaces.yaml is merged into it and kept)"
            )
        if ctx.graph_declaration_pending:
            print("- Desk graph declaration: .sldb/store.yaml differs from the package's project_graph")
        if ctx.renaming_globs_pending:
            print("- Include declaration: .sldb/store.yaml lacks the package's renaming globs (drawer-<stem>)")
        if ctx.pending_local_types:
            print(f"- Unregistered desk-local task types: {', '.join(ctx.pending_local_types)}")
        if ctx.invalid_docs:
            print(f"- Stale document hashes: {', '.join(ctx.invalid_docs)}")

    @staticmethod
    def _print_divergence_invalid(ctx: _UpdateContext) -> None:
        if ctx.store_invalid_docs:
            print(f"- Invalid documents (not written): {len(ctx.store_invalid_docs)} document(s)")
            for rel, what in ctx.store_invalid_docs:
                print(f"  - {rel}: {what}")
        if ctx.legacy_pending:
            print(f"- Legacy task states to migrate: {len(ctx.legacy_pending)} task(s)")
            for state in ctx.legacy_pending:
                for line in state.migration_lines():
                    print(f"  - {line}")
        if ctx.legacy_keys_pending:
            print(f"- Legacy task frontmatter keys to remove: {len(ctx.legacy_keys_pending)} key(s)")
            for item in ctx.legacy_keys_pending:
                print(f"  - {item.pending_line()}")
        if ctx.invalid_tasks:
            print(f"- Invalid task documents (not written): {len(ctx.invalid_tasks)} task(s)")
            for state in ctx.invalid_tasks:
                print(f"  - {state.finding()}")

    def _apply_desk_repairs(self, ctx: _UpdateContext) -> int:
        if ctx.stale_lifecycle:
            for change in ctx.lifecycle.retire_stale_renamed_lifecycle_edges(ctx.root):
                print(f"Lifecycle graph: {change}")
        self._apply_desk_scaffold(ctx)
        self._apply_register_models(ctx)
        local_error = self._apply_local_task_types(ctx)
        if local_error is not None:
            return local_error
        declaration_error = self._apply_store_declarations(ctx)
        if declaration_error is not None:
            return declaration_error
        self._apply_retire_local_rules(ctx)
        tracking_error = self._apply_track_untracked(ctx)
        if tracking_error is not None:
            return tracking_error
        self._apply_untrack_missing_docs(ctx)
        # Always rehash and rebuild the derived indexes (edges included): a lifecycle edge written
        # or retired above is invisible to `advance` until the edge index is rebuilt.
        if (ctx.root / ".sldb").exists():
            update_store_indexes(ctx.root / ".sldb", package_pythonpath(), wait=False)
            print("Updated store derived indexes.")
        # Exit 1 while a task or another document needs its owner's decision or a repair could not
        # run (the same as the dry-run, which exits 1 with any divergence).
        return 1 if any((ctx.invalid_tasks, ctx.store_invalid_docs, ctx.failed)) else 0

    @staticmethod
    def _apply_desk_scaffold(ctx: _UpdateContext) -> None:
        if not any((ctx.missing_desk_files, ctx.lifecycle_rewrites, ctx.lifecycle_missing)):
            return
        scaffold = seed_desk(ctx.root, restore_managed=True)
        if ctx.missing_desk_files:
            print("Scaffolded missing desk structure.")
        for change in ctx.lifecycle.seed_changes(ctx.root, scaffold):
            print(f"Lifecycle graph: {change}")

    @staticmethod
    def _apply_register_models(ctx: _UpdateContext) -> None:
        if not ctx.unregistered_models:
            return
        if ctx.bootstrap.init_local_store(ctx.root) == 0:
            print("Registered missing models.")
        else:
            print(
                "Error: could not register the missing models (sldb rejects a tracked document; see the report above)."
            )
            ctx.failed = True

    @staticmethod
    def _apply_local_task_types(ctx: _UpdateContext) -> int | None:
        try:
            for change in register_local_task_type_models(ctx.root):
                print(f"- {change}")
        except Exception as exc:
            print(f"Error: {exc}")
            return 1
        return None

    @staticmethod
    def _apply_store_declarations(ctx: _UpdateContext) -> int | None:
        # Always: a store this --apply just created has no declaration yet (idempotent).
        legacy_tags = legacy_tag_registry_pending(ctx.root)
        try:
            declared_tags = sync_tag_declaration(ctx.root)
        except Exception as exc:
            print(f"Error: could not declare the tag namespaces: {exc}")
            return 1
        if declared_tags:
            print("Declared the tag namespaces in .sldb/store.yaml.")
        if declared_tags and legacy_tags:
            print(
                f"Merged {LEGACY_TAG_REGISTRY.as_posix()} into .sldb/store.yaml (tag_namespaces); the file is "
                "kept and its notes keep winning on each update."
            )
        if declare_desk_graph(ctx.root):
            print("Declared the desk graph (project_graph) in .sldb/store.yaml.")
        if declare_renaming_globs(ctx.root):
            print("Declared the package's renaming globs in .sldb/store.yaml.")
        return None

    @staticmethod
    def _apply_retire_local_rules(ctx: _UpdateContext) -> None:
        # Copies of lifecycle rules the linked store applies go before tracking anything:
        # a store this --apply just created linked the package store above, so recompute.
        for change in ctx.lifecycle.retire_local_lifecycle_rules(ctx.root):
            print(f"Lifecycle graph: {change}")

    def _apply_track_untracked(self, ctx: _UpdateContext) -> int | None:
        # Recomputed: the scaffold may have written declared documents (the lifecycle graph).
        ctx.untracked_docs = pending_desk_includes(ctx.root) if ctx.desk_dir.exists() and ctx.store_dir.exists() else []
        if not ctx.untracked_docs:
            return None
        declared_models = {path: model_name for model_name, path in ctx.untracked_docs}
        try:
            ctx.lifecycle.ensure_rule_model(ctx.root)
            tracked_paths = apply_desk_includes(ctx.root)
        except Exception as exc:
            # apply_includes tracks in order and stops at the first document sldb rejects, so
            # the first one still pending is the one the rule (named in ``exc``) refused.
            try:
                refused = next(iter(pending_desk_includes(ctx.root)), None)
            except Exception:
                refused = None
            where = f" ({refused[1]})" if refused else ""
            print(f"Error: could not track the declared desk documents{where}: {exc}")
            return 1
        for path in tracked_paths:
            model_name = declared_models.get(path, "its declared model")
            line = ctx.lifecycle.tracked_line(model_name, path)
            print(f"Lifecycle graph: {line}" if line else f"Tracked {path} as {model_name}.")
        return None

    @staticmethod
    def _apply_untrack_missing_docs(ctx: _UpdateContext) -> None:
        if not ctx.missing_docs:
            return
        # A tracked document whose file is gone must be untracked, not
        # re-indexed: the store would keep describing something that is not there.
        DeskCLI._untrack_missing_names(ctx.root / ".sldb", ctx.missing_docs, package_pythonpath())
