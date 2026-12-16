"""Initialize a desk from the packaged declaration, creating only what is missing."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from sldb.api import (
    DeclaredStore,
    Seed,
    StoreDeclaration,
    add_model,
    init_store,
    install_package,
    is_model_registered,
    render_payload,
    scaffold_store,
)

from .models.registry import package_declaration

DATA_DIR = Path(__file__).resolve().parent / "data"

TAG_MODELS = ["AtomDoc", "ProtoAtomDoc", "TaskDoc"]
_REVIEWER_SEED = "runtime-pi-deepseek-flash"


def _declared() -> StoreDeclaration:
    return StoreDeclaration.model_validate(
        yaml.safe_load((DATA_DIR / "desk_declaration.yaml").read_text(encoding="utf-8"))
    )


def _replace(value: Any, name: str) -> Any:
    if isinstance(value, str):
        return value.replace("{desk_name}", name)
    if isinstance(value, list):
        return [_replace(item, name) for item in value]
    if isinstance(value, dict):
        return {key: _replace(item, name) for key, item in value.items()}
    return value


def _seed_text(seed: Any, name: str) -> str:
    if seed.text is not None:
        return seed.text.replace("{desk_name}", name)
    if seed.file is not None:
        return (DATA_DIR / seed.file).read_text(encoding="utf-8").replace("{desk_name}", name)
    document = dict(seed.document)
    payload = _replace(dict(document["payload"]), name)
    if document["name"] == _REVIEWER_SEED:
        payload["system_prompt"] = (DATA_DIR / "reviewer_system_prompt.txt").read_text(encoding="utf-8")
    from . import models

    return render_payload(getattr(models, document["model"]), payload) + "\n"


def _merge_declaration(root: Path, declared: StoreDeclaration) -> None:
    """Add the packaged tag namespaces, tag models, includes and project graph the store lacks."""
    store = DeclaredStore.at(root / ".sldb")
    current = store.load_declaration()
    have_names = {item.name for item in current.tag_namespaces}
    namespaces = (
        [*current.tag_namespaces, *[ns for ns in declared.tag_namespaces if ns.name not in have_names]]
        if declared.tag_namespaces
        else current.tag_namespaces
    )
    have_rules = {repr(sorted(rule.items())) for rule in current.include}
    include = [*current.include, *[rule for rule in declared.include if repr(sorted(rule.items())) not in have_rules]]
    update: dict[str, Any] = {}
    if namespaces != current.tag_namespaces:
        update["tag_namespaces"] = namespaces
    if not current.tag_models:
        update["tag_models"] = list(TAG_MODELS)
    if include != current.include:
        update["include"] = include
    if current.project_graph is None and declared.project_graph is not None:
        update["project_graph"] = declared.project_graph
    if update:
        store.save_declaration(current.model_copy(update=update))


def init_desk(root: str | Path) -> Path:
    """Create the desk at ``root`` if missing parts; idempotent. Returns the resolved root."""
    root = Path(root).resolve()
    store = root / ".sldb"
    if not store.exists():
        init_store(root)
    declared = _declared()
    install_package(store, package_declaration())
    if not is_model_registered(store, "RuleDoc"):
        add_model(store, "sldb.models.rule_doc:RuleDoc", pythonpath=str(root))
    _merge_declaration(root, declared)
    seeds = [Seed(path=seed.path, mode="if_missing", text=_seed_text(seed, root.name)) for seed in declared.seeds]
    scaffold_store(root, declaration=StoreDeclaration(folders=declared.folders, seeds=seeds), apply=True)
    from sldb.api import build_store  # track seeded documents under the declared include models

    build_store(store, apply=True, pythonpath=str(root))
    return root
