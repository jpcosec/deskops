"""Initialize a desk from the packaged declaration, creating only what is missing."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml
from sldb.api import (
    DeclaredStore,
    Seed,
    StoreDeclaration,
    add_model,
    init_store,
    install_merge_driver,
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


def _git_toplevel(root: Path) -> Path | None:
    """The git toplevel containing ``root`` (None outside git or without git)."""
    try:
        probed = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if probed.returncode != 0 or not probed.stdout.strip():
        return None
    return Path(probed.stdout.strip()).resolve()


def _merge_driver_missing(root: Path) -> list[str]:
    """The merge-driver pieces missing at ``root`` ([] outside git or when complete)."""
    top = _git_toplevel(root)
    if top is None:
        return []
    rel = (root / ".sldb").resolve().relative_to(top).as_posix()
    wanted = [
        f"{rel}/core/store_index.yaml merge=sldb",
        f"{rel}/core/models/*.yaml merge=sldb",
        f"{rel}/store.yaml merge=sldb",
    ]
    try:
        present = (top / ".gitattributes").read_text(encoding="utf-8").splitlines()
    except OSError:
        present = []
    missing = [f".gitattributes lacks: {line}" for line in wanted if line not in present]
    configured = subprocess.run(
        ["git", "-C", str(root), "config", "--local", "--get", "merge.sldb.driver"],
        capture_output=True,
        text=True,
        check=False,
    )
    if not configured.stdout.strip():
        missing.append("git config lacks: merge.sldb.driver")
    return missing


def _ensure_merge_driver(root: Path) -> list[str]:
    """Install sldb's git merge driver for the store when its desk is a git repo.

    Idempotent. Outside git it does nothing; a git failure is reported on stderr
    and does not break the caller. Returns the .gitattributes lines and git config
    keys it wrote.
    """
    if _git_toplevel(root) is None:
        return []
    try:
        result = install_merge_driver(root / ".sldb")
    except Exception as exc:  # noqa: BLE001 - a failed install warns, it never breaks init
        print(f"Warning: could not install the sldb merge driver: {exc}", file=sys.stderr)
        return []
    return [*result.get("attributes", []), *result.get("config", [])]


def _inherit_from_deskops(store: Path, root: Path) -> None:
    """In a store that links deskops' store as 'deskops', deskops' own models are inherited, not copied.

    ``install_package`` registers each model locally; a model the linked owner already has is
    converted in place to an inherited one (``sldb models inherit deskops:<Model>``), so sldb's
    check does not see a shadowed copy. A store without that link (deskops' own) keeps them local.
    """
    from sldb.api import inherit_model, load_store_declaration, store_links

    from .models.registry import MODEL_REFS

    owner = next((link for link in store_links(store) if link["name"] == "deskops" and link["status"] == "ok"), None)
    if owner is None or Path(owner["resolved"]).resolve() == store.resolve():
        return
    for entry in load_store_declaration(store).models or []:
        name = entry.get("name")
        if name in MODEL_REFS and entry.get("model_ref") == MODEL_REFS[name] and not entry.get("origin"):
            inherit_model(store, f"deskops:{name}", pythonpath=str(root))


def init_desk(root: str | Path) -> Path:
    """Create the desk at ``root`` from the packaged declaration, idempotent; returns the root.

    Creates the ``.sldb`` store when missing, installs the packaged package declaration,
    registers ``RuleDoc`` if absent, merges packaged tag namespaces, tag models, includes and
    project graph into the store declaration, scaffolds declared folders and if-missing seeds,
    tracks seeded documents with sldb's ``build_store`` and ensures the sldb git merge driver
    when inside a git repo.
    """
    root = Path(root).resolve()
    store = root / ".sldb"
    if not store.exists():
        init_store(root)
    declared = _declared()
    install_package(store, package_declaration())
    _inherit_from_deskops(store, root)
    if not is_model_registered(store, "RuleDoc"):
        add_model(store, "sldb.models.rule_doc:RuleDoc", pythonpath=str(root))
    _merge_declaration(root, declared)
    seeds = [Seed(path=seed.path, mode="if_missing", text=_seed_text(seed, root.name)) for seed in declared.seeds]
    scaffold_store(root, declaration=StoreDeclaration(folders=declared.folders, seeds=seeds), apply=True)
    from sldb.api import build_store  # track seeded documents under the declared include models

    build_store(store, apply=True, pythonpath=str(root))
    _ensure_merge_driver(root)
    return root
