"""The desk the package declares: its ``StoreDeclaration`` (folders, seeds, includes, project graph)
and the seeding that applies it through ``sldb.api.scaffold_store``."""

from __future__ import annotations

import functools
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from deskops.core.paths import DESK_DATA_PATH, DESK_DECLARATION_PATH


@dataclass
class DeskScaffoldResult:
    created_paths: list[Path]
    #: Managed seeds whose bytes differed from the package's and were restored (the lifecycle graph).
    rewritten_paths: list[Path] = field(default_factory=list)

    @property
    def wrote_anything(self) -> bool:
        return bool(self.created_paths or self.rewritten_paths)


#: The one placeholder the desk templates use (CC36, e3): replaced with the project directory's
#: name by ``str.replace``; the JSON and YAML templates have braces of their own.
DESK_NAME_PLACEHOLDER = "{desk_name}"

#: Re-exported from ``deskops.core.paths`` (layer R2 in capas.md): core readers of the declaration
#: must not import this ops module. ``DESK_TEMPLATES_PATH`` stays derived here.
DESK_TEMPLATES_PATH = DESK_DATA_PATH / "templates"

#: The document seed whose ``system_prompt`` is code (``deskops.core.review.SYSTEM``), not
#: declaration data (CC36, f3).
_REVIEW_RUNTIME_SEED = "runtime-pi-deepseek-flash"

#: Where ``deskops retire`` (and ``atoms delete``) records each removal; a seeded path
#: recorded here is never seeded again (mirror of ``deskops.core.retire.RETIREMENTS_LOG``,
#: kept here so the seeding does not import the retiring service).
RETIREMENTS_LOG = Path("desk") / "retirements.jsonl"


def retired_paths(target_path: Path) -> set[str]:
    """The project-relative paths recorded in ``desk/retirements.jsonl`` under ``target_path``.

    A missing log means nothing was retired; a malformed line is skipped rather than
    refusing the scaffold (the log is a record, not a gate)."""
    log_path = Path(target_path) / RETIREMENTS_LOG
    if not log_path.is_file():
        return set()
    paths = set()
    for line in log_path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict) and isinstance(entry.get("path"), str):
            paths.add(entry["path"])
    return paths


def desk_declaration(name: str) -> Any:
    """The desk declaration (``deskops/data/desk_declaration.yaml``) for a desk called ``name``.

    The ``folders`` and ``include`` rules are the file's; every seed comes back rendered as
    ``text`` with its ``mode``: ``file:`` templates read from ``deskops/data/`` and ``document:``
    payloads rendered through their deskops model, both with ``{desk_name}`` replaced. The bytes
    are the ones ``deskops init`` always wrote, and sldb only has to write them: its own
    ``document`` seed resolves the model from the store, which ``desk install`` and the first desk
    operation do not have yet. The lifecycle graph's seeds are ``managed``: a desk's copy that
    differs is rewritten.
    """
    st = DESK_DECLARATION_PATH.stat()
    return _desk_declaration(name, st.st_mtime_ns, st.st_size).model_copy(deep=True)


@functools.lru_cache(maxsize=8)
def _desk_declaration(name: str, _mtime_ns: int, _size: int) -> Any:
    """``desk_declaration`` once per process and state of the declaration file: its seeds are
    package data and deskops' own models, so a long-lived process (``sldb.resident``) renders
    them once instead of on every desk operation (``ensure_workspace``)."""
    from sldb.api import Seed, StoreDeclaration

    # Legítimo: es la configuración empaquetada de deskops (deskops/data/), no la declaración de un store.
    declared = StoreDeclaration.model_validate(yaml.safe_load(DESK_DECLARATION_PATH.read_text(encoding="utf-8")))
    seeds = [Seed(path=seed.path, mode=seed.mode, text=_seed_text(seed, name)) for seed in declared.seeds]
    return StoreDeclaration(
        folders=declared.folders, seeds=seeds, include=declared.include, project_graph=declared.project_graph
    )


def _seed_text(seed: Any, name: str) -> str:
    if seed.text is not None:
        return seed.text.replace(DESK_NAME_PLACEHOLDER, name)
    if seed.file is not None:
        template = (DESK_DATA_PATH / seed.file).read_text(encoding="utf-8")
        return template.replace(DESK_NAME_PLACEHOLDER, name)
    document = seed.document
    payload = _replace_desk_name(document["payload"], name)
    if document["name"] == _REVIEW_RUNTIME_SEED:
        from deskops.core.review import SYSTEM

        payload["system_prompt"] = SYSTEM
    return _render_document(document["model"], payload)


def _render_document(model_name: str, payload: dict[str, Any]) -> str:
    """A document seed rendered by its model, as ``deskops init`` rendered the Board."""
    from sldb.api import render_payload as render_model_markdown

    import deskops.core.models as models

    return render_model_markdown(getattr(models, model_name), payload) + "\n"


def _replace_desk_name(value: Any, name: str) -> Any:
    if isinstance(value, str):
        return value.replace(DESK_NAME_PLACEHOLDER, name)
    if isinstance(value, list):
        return [_replace_desk_name(item, name) for item in value]
    if isinstance(value, dict):
        return {key: _replace_desk_name(item, name) for key, item in value.items()}
    return value


def seed_desk(target_path: Path, *, apply: bool = True, restore_managed: bool = False) -> DeskScaffoldResult:
    """Create the declared desk folders and seed files that are missing and, with
    ``restore_managed``, restore the managed ones that differ (``sldb.api.scaffold_store``).

    A desk's own files are ``if_missing`` seeds, so a desk that exists keeps them. The lifecycle
    graph's documents are ``managed``: ``deskops init`` and ``deskops desk update --apply`` restore
    a desk's copy that differs (``rewritten_paths``) and report it; every other scaffold (the first
    desk operation, ``doctor --repair``) only creates what is missing, so an edit to the desk's
    lifecycle is never undone silently. ``created_paths`` are the absolute paths of what was
    created, folders first and then seeds in declaration order; with ``apply=False`` nothing is
    written and both lists are what a run would do. A rewritten document the store tracks is
    reindexed (sldb's scaffold writes the file but does not rehash it). A seed whose path
    ``desk/retirements.jsonl`` records as retired is left out altogether: a retirement
    persists, so the next scaffold (``ensure_workspace`` on ``add task``, ``doctor
    --repair``, ``desk update --apply``) does not write the file again. The
    activation/closeout rule seeds are likewise left out when the linked package store
    already applies rules of those names to this desk (``lifecycle.linked_rule_names``).
    """
    from sldb.api import Seed, scaffold_store

    declaration = _seed_declaration(target_path, restore_managed, Seed)
    report = scaffold_store(target_path, declaration=declaration, apply=apply)
    if apply and report.rewritten:
        _reindex_rewritten(target_path)
    return DeskScaffoldResult(
        created_paths=[target_path / relative for relative in report.created],
        rewritten_paths=[target_path / relative for relative in report.rewritten],
    )


def _seed_declaration(target_path: Path, restore_managed: bool, seed_cls: Any) -> Any:
    declaration = desk_declaration(target_path.name)
    retired = retired_paths(target_path)
    if retired:
        declaration = declaration.model_copy(
            update={"seeds": [seed for seed in declaration.seeds if seed.path not in retired]}
        )
    declaration = _without_linked_rule_seeds(target_path, declaration)
    if restore_managed:
        declaration = _keep_desk_hooks(target_path, declaration)
    else:
        declaration = declaration.model_copy(
            update={
                "seeds": [
                    seed_cls(path=seed.path, mode="if_missing", text=seed.text) for seed in declaration.seeds
                ]
            }
        )
    return declaration


def _without_linked_rule_seeds(target_path: Path, declaration: Any) -> Any:
    # A desk that inherits its models from the linked package store gets no local copies
    # of the activation/closeout rules that store applies: seeding its own would only
    # drift from the package's. A desk without that link keeps the seeds (and
    # ``write_lifecycle_graph`` retires copies a linked rule has come to replace).
    from deskops.core import lifecycle as lifecycle_service

    linked_rules = lifecycle_service.linked_rule_names(Path(target_path))
    if not linked_rules:
        return declaration
    return declaration.model_copy(
        update={
            "seeds": [
                seed
                for seed in declaration.seeds
                if Path(seed.path).stem not in linked_rules
                or not Path(seed.path).name.startswith(("rule-activation-", "rule-closeout-"))
            ]
        }
    )


def _reindex_rewritten(target_path: Path) -> None:
    from sldb.api import store_exists

    if not store_exists(target_path / ".sldb"):
        return
    from sldb.api import update_store_indexes

    from deskops.core.paths import package_pythonpath

    update_store_indexes(target_path / ".sldb", package_pythonpath(), wait=False)


def declare_desk_graph(root: Path, *, apply: bool = True) -> bool:
    """Whether the store's ``project_graph`` differs from the package's (``desk_declaration.yaml``);
    with ``apply``, rewrite it (sldb's ``save_declaration``). The package's wins, as with the
    lifecycle seeds; a store without ``store.yaml`` is left alone (``deskops.graph.desk_graph``
    reads the package's then). Idempotent: a second run finds nothing to do.
    """
    from sldb.api import DeclaredStore

    from deskops.core.project_graph import declared_desk_graph

    store = DeclaredStore.at(Path(root) / ".sldb")
    if not store.declaration_path().is_file():
        return False
    current = store.load_declaration()
    if current.project_graph == declared_desk_graph():
        return False
    if apply:
        store.save_declaration(current.model_copy(update={"project_graph": declared_desk_graph()}))
    return True


def _keep_desk_hooks(target_path: Path, declaration: Any) -> Any:
    """The declaration with each lifecycle seed carrying the desk's own ``attributes.hooks``.

    The hooks of a transition belong to the desk: rewriting a managed seed copies the whole
    list, in order, from the desk's file (the package declares none, so nothing is merged)."""
    from sldb.api import Seed

    from deskops.core import lifecycle

    prefix = lifecycle.LIFECYCLE_DIR.as_posix() + "/"
    seeds = []
    for seed in declaration.seeds:
        desk_file = target_path / seed.path
        if seed.path.startswith(prefix) and seed.text is not None and desk_file.is_file():
            desk_text = desk_file.read_text(encoding="utf-8")
            hooks = lifecycle.hooks_from_text(desk_text)
            if hooks is not None:
                text = lifecycle.with_hooks(seed.text, hooks, lifecycle.provenance_from_text(desk_text))
                seed = Seed(path=seed.path, mode=seed.mode, text=text)
        seeds.append(seed)
    return declaration.model_copy(update={"seeds": seeds})


def desk_seed_text(name: str, path: str) -> str:
    """The text the desk seed at ``path`` (project-relative) carries for a desk called ``name``."""
    for seed in desk_declaration(name).seeds:
        if seed.path == path:
            return seed.text
    raise KeyError(path)


def default_ritual_text(ritual_id: str, name: str) -> str:
    """The ritual `deskops init` writes for one lifecycle state."""
    return desk_seed_text(name, f"desk/rituals/{ritual_id.removeprefix('ritual-')}.md")


def _pending_copied_tasks(root: Path) -> list[tuple[str, str]]:
    """``(model, path)`` of each ``desk/tasks/task-*.md`` the store does not track yet.

    ``add task`` tracks the tasks it writes under their type's model, but no declared
    include covers ``desk/tasks/``: a task copied or written there directly would stay
    untracked while ``desk update`` reports the desk up to date. An include glob cannot
    choose the model (sldb names one model per rule), so the type is read from the
    file's own ``task_type`` frontmatter against the desk's registered task types. A
    ``task_type`` the desk does not register (empty, legacy or unknown) tracks as the
    generic ``TaskDoc``, whose ``task_type`` field accepts any string; rewriting the
    frontmatter is the owner's decision, not tracking's. A task the model rejects is not
    pending: it stays untracked until its owner (or the legacy-state migration) fixes it."""
    root = root.resolve()
    tasks_dir = root / "desk" / "tasks"
    if not tasks_dir.is_dir():
        return []
    tracked = _tracked_desk_paths(root)
    pending = [path for path in sorted(tasks_dir.glob("task-*.md")) if path.relative_to(root).as_posix() not in tracked]
    if not pending:
        return []
    pending = _without_invalid_tasks(root, pending)
    if not pending:
        return []
    from deskops.core.tasks import registered_task_types

    registry = registered_task_types(root)
    return [_pending_task_row(root, path, registry) for path in pending]


def _tracked_desk_paths(root: Path) -> set[str]:
    store_dir = root / ".sldb"
    if not store_dir.exists():
        return set()
    from sldb.api import DeclaredStore

    try:
        return {path for _model, path, _name in DeclaredStore.at(store_dir).tracked_rows()}
    except Exception:
        return set()


def _without_invalid_tasks(root: Path, pending: list[Path]) -> list[Path]:
    # A task its model rejects waits for its owner untracked (``desk update`` reports it as
    # invalid): tracking it here with ``force=True`` would put a document the lifecycle
    # validator refuses into the store.
    from deskops.ops.migrations.task_migrations import legacy_task_states

    migratable, unmigratable = legacy_task_states(root)
    invalid = {state.rel for state in [*migratable, *unmigratable]}
    return [path for path in pending if path.relative_to(root).as_posix() not in invalid]


def _pending_task_row(root: Path, path: Path, registry: dict) -> tuple[str, str]:
    from deskops.core.util import frontmatter

    try:
        raw_type = str(frontmatter(path.read_text(encoding="utf-8")).get("task_type") or "").strip()
    except Exception:
        raw_type = ""
    model = registry.get(raw_type)
    return ((model.__name__ if model is not None else "TaskDoc"), path.relative_to(root).as_posix())


def pending_desk_includes(root: Path) -> list[tuple[str, str]]:
    """``(model, path)`` of each desk document the declared includes name and the store does not
    track yet, plus each untracked ``desk/tasks/task-*.md`` under the model its ``task_type``
    selects: what ``apply_desk_includes`` would track (every declared file when there is no store)."""
    from sldb.api import DeclaredStore, declared_files

    root = root.resolve()
    store_dir = root / ".sldb"
    declaration = desk_declaration(root.name)
    rows = (
        DeclaredStore.at(store_dir).pending_includes(declaration)
        if store_dir.exists()
        else declared_files(root, declaration)
    )
    pending = [(model, path) for model, path, _name in rows if (root / path).is_file()]
    named = {path for _model, path in pending}
    pending.extend(row for row in _pending_copied_tasks(root) if row[1] not in named)
    return pending


def apply_desk_includes(root: Path) -> list[str]:
    """Track every pending declared desk document under its declared model, plus each untracked
    ``desk/tasks/task-*.md`` under the model its ``task_type`` selects; the paths tracked.

    The package's glob rules that rename what they match (``name_prefix``, the drawer's
    ``drawer-<stem>``) are first written to the store's ``store.yaml``: sldb itself must name
    those files that way (``sldb stores build``), and the glob then covers each new one instead
    of a path list that grows with every candidate."""
    from sldb.api import DeclaredStore, track_document_file

    root = root.resolve()
    store = DeclaredStore.at(root / ".sldb")
    declaration = desk_declaration(root.name)
    declare_renaming_globs(root)
    tracked = store.apply_includes(declaration)
    # Untracked tasks under desk/tasks/ (copied or written by hand): no include names
    # them, and a glob could not pick each file's model from its task_type anyway.
    copied = _pending_copied_tasks(root)
    if copied:
        # A desk-local type a copied task names registers first, as desk update does.
        from deskops.ops.migrations.task_migrations import register_local_task_type_models

        register_local_task_type_models(root)
        copied = _pending_copied_tasks(root)
        for model_name, rel in copied:
            track_document_file(
                root / ".sldb", model_name, root / rel, name=Path(rel).stem, pythonpath=str(root), force=True
            )
            tracked.append(rel)
    return tracked


def declare_renaming_globs(root: Path, *, apply: bool = True) -> bool:
    """Whether ``store.yaml`` lacks a package glob rule that renames what it matches
    (``name_prefix``); with ``apply``, add those rules. Idempotent."""
    from sldb.api import DeclaredStore

    root = root.resolve()
    store = DeclaredStore.at(root / ".sldb")
    wanted = [rule for rule in desk_declaration(root.name).include if "glob" in rule and rule.get("name_prefix")]
    if not wanted or not store.declaration_path().is_file():
        return False
    current = store.load_declaration()
    have = {(rule.get("model"), rule.get("glob")) for rule in current.include}
    missing = [dict(rule) for rule in wanted if (rule["model"], rule["glob"]) not in have]
    if missing and apply:
        store.save_declaration(current.model_copy(update={"include": [*current.include, *missing]}))
    return bool(missing)
