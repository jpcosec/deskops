"""Tag namespaces a desk declares: loading, axis folders and findings, for the atoms/tags services and CLI."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from deskops.core.models.atom import ATOM_TAG_PATTERN

NAMESPACE_PATTERN = re.compile(r"^[a-z][a-z0-9_-]*$")
# The tag form is the model's (AtomDoc.tags); this is the same pattern with the namespace named.
TAG_PATTERN = re.compile(ATOM_TAG_PATTERN.replace("^[a-z][a-z0-9_-]*:", "^(?P<namespace>[a-z][a-z0-9_-]*):"))

#: The registry file a desk kept before its namespaces lived in ``store.yaml``; ``desk update
#: --apply`` moves its entries into the declaration (as SKOS notes) and deletes it.
LEGACY_REGISTRY = Path("desk") / "atoms" / "tag-namespaces.yaml"


def package_namespaces() -> list[Any]:
    """The namespaces every desk declares (``tag_namespaces`` of the package declaration)."""
    from sldb.api import StoreDeclaration

    from deskops.core.paths import DESK_DECLARATION_PATH

    # Legítimo: lee la configuración empaquetada de deskops (deskops/data/), no un store.
    declared = yaml.safe_load(DESK_DECLARATION_PATH.read_text(encoding="utf-8"))
    return list(
        StoreDeclaration.model_validate({"tag_namespaces": declared.get("tag_namespaces") or []}).tag_namespaces
    )


def load_namespaces(root: Path) -> dict[str, dict[str, Any]]:
    """The namespaces the desk's store declares, by name (``sldb.api.tag_namespaces``)."""
    from sldb.api import tag_namespaces

    store = tag_store(root)
    return {item["name"]: item for item in tag_namespaces(store)} if store is not None else {}


def _legacy_entries(root: Path) -> dict[str, dict[str, Any]]:
    path = Path(root) / LEGACY_REGISTRY
    if not path.is_file():
        return {}
    # Legítimo: registro legacy que solo se lee para migrarlo a store.yaml (sync_tag_declaration lo borra).
    loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    namespaces = loaded.get("namespaces") or {}
    if not isinstance(namespaces, dict):
        raise ValueError(f"Invalid atom tag namespace registry at {path}")
    return dict(namespaces)


def _notes(entry: dict[str, Any]) -> dict[str, Any]:
    """A registry entry as SKOS notes: its meaning is the definition, when to use it and when
    not the scope note."""
    use, avoid = str(entry.get("use_when") or "").strip(), str(entry.get("do_not_use_when") or "").strip()
    scope = " ".join(
        part for part in (f"Use when: {use}" if use else "", f"Not when: {avoid}" if avoid else "") if part
    )
    notes = {
        "definition": str(entry.get("meaning") or "").strip() or None,
        "scope_note": scope or None,
        "examples": list(entry.get("examples") or []),
    }
    return {key: value for key, value in notes.items() if value}


def add_namespace(
    root: Path,
    namespace: str,
    *,
    meaning: str,
    use_when: str,
    do_not_use_when: str,
    examples: list[str],
) -> Path:
    """Declare a new namespace, with its SKOS notes, in the desk's ``store.yaml``; returns that file."""
    from sldb.api import DeclaredStore, TagNamespace

    namespace = namespace.strip()
    if not NAMESPACE_PATTERN.fullmatch(namespace):
        raise ValueError("Namespace must match ^[a-z][a-z0-9_-]*$.")
    for example in examples:
        match = TAG_PATTERN.fullmatch(example)
        if match is None or match.group("namespace") != namespace:
            raise ValueError(f"Example '{example}' must use namespace '{namespace}'.")
    store_dir = tag_store(root)
    if store_dir is None:
        raise ValueError("The desk has no .sldb store to declare the namespace in; run 'deskops init'.")
    sync_tag_declaration(root)
    store = DeclaredStore.at(store_dir)
    current = store.load_declaration() if store.declaration_path().is_file() else store.declare()
    if any(item.name == namespace for item in current.tag_namespaces):
        raise ValueError(f"Atom tag namespace '{namespace}' already exists.")
    entry = {"meaning": meaning, "use_when": use_when, "do_not_use_when": do_not_use_when, "examples": examples}
    added = TagNamespace(name=namespace, hierarchical=namespace not in FLAT_NAMESPACES, **_notes(entry))
    store.save_declaration(
        current.model_copy(
            update={
                "tag_namespaces": sorted([*current.tag_namespaces, added], key=lambda item: item.name),
                "tag_models": list(TAG_MODELS),
            }
        )
    )
    return store.declaration_path()


def axis_values(tags: list[str], axis: str) -> list[str]:
    """Return the sorted unique values carried by tags of the axis namespace."""
    values: set[str] = set()
    for tag in tags:
        match = TAG_PATTERN.fullmatch(str(tag))
        if match is not None and match.group("namespace") == axis:
            values.add(str(tag).split(":", 1)[1])
    return sorted(values)


def folder_axis_value(tags: list[str], axis: str) -> str | None:
    """Return the single folder-axis value for an atom, or None when absent.

    Raises ValueError when the atom carries more than one value of the axis
    namespace, because the physical folder placement must be deterministic.
    """
    values = axis_values(tags, axis)
    if len(values) > 1:
        raise ValueError(
            f"Atom carries multiple '{axis}' axis values: {', '.join(values)}. "
            f"The folder axis requires exactly one '{axis}:<value>' tag; "
            "remove the extra axis tags or split the atom."
        )
    return values[0] if values else None


def axis_folder(value: str) -> Path:
    """The folder an axis value places an atom in: sldb's ``tag_folder`` (``a.b`` -> ``a/b``).

    An empty segment (``a..b``, ``a.``) is a ``ValueError``; the atom model never lets one in
    (``check_atom_tags``).
    """
    from sldb.api import tag_folder

    return Path(tag_folder(value))


# --- The tag declaration of the store (CC35d resto, e1) ------------------------------------
#
# The desk's namespaces live in ``.sldb/store.yaml`` (``tag_namespaces``, with SKOS notes for
# who tags), and sldb checks them as the rule family ``builtin:tag_namespace:<name>``
# (docs/architecture/tags.md in sldb). ``sync_tag_declaration`` rewrites the declaration only
# when it differs, and moves a legacy ``desk/atoms/tag-namespaces.yaml`` into it.

#: The models whose tags the family checks: atoms and protoatoms (the protoatom exists to hang
#: from a domain). Tasks, pills and the rest carry namespaces the store does not declare.
TAG_MODELS = ["AtomDoc", "ProtoAtomDoc", "TaskDoc"]
#: Flat namespaces (no hierarchy) the store always declares: ``host`` marks the machine that runs a
#: task, ``owner`` the person or agent responsible for it, and ``workspace``, ``artifact`` and
#: ``source`` are what tasks already carry now that ``TaskDoc`` is a tag model (``tag_models``
#: is global in sldb). Values are not restricted.
FLAT_NAMESPACES = ("host", "owner", "workspace", "artifact", "source")
#: A ``domain:a.b`` tag is anchored by the CrossroadDoc whose ``path`` is ``a.b``.
DOMAIN_ANCHOR = {"model": "CrossroadDoc", "field": "path", "value": "bare"}


def tag_store(root: Path) -> Path | None:
    """The desk's store, or None when the repository has none (then nothing is checked)."""
    from sldb.api import store_exists

    store = Path(root) / ".sldb"
    return store if store_exists(store) else None


def wanted_tag_declaration(root: Path, current: list[Any] | None = None) -> tuple[list[Any], list[str]]:
    """``(tag_namespaces, tag_models)`` the store must declare.

    The store's own namespaces stay as declared; a legacy ``tag-namespaces.yaml`` adds its
    entries (its notes win, as the file did); the flat namespaces are always there. A store that
    declares none and has no registry gets the package's namespaces. ``folder_axis`` is not
    declared: the atom folder axis is ``desk/config.json``'s ``atom_folder_axis``, which
    ``config.local.json`` may override per machine.
    """
    from deskops.core.models.atom import DOMAIN_NAMESPACE

    current = list(current or [])
    legacy = _legacy_entries(root)
    package = {item.name: item for item in package_namespaces()}
    by_name = {item.name: item for item in current}
    names = _wanted_namespace_names(by_name, legacy, package)
    namespaces = [
        _tag_namespace(name, by_name.get(name) or package.get(name), legacy, name == DOMAIN_NAMESPACE)
        for name in sorted(names)
    ]
    return namespaces, list(TAG_MODELS)


def _wanted_namespace_names(by_name: dict, legacy: dict, package: dict) -> list[str]:
    names = list(by_name) + [name for name in legacy if name not in by_name]
    if not names:
        names = list(package)
    names += [name for name in FLAT_NAMESPACES if name not in names]
    return names


def _tag_namespace(name: str, base: Any, legacy: dict, is_domain: bool) -> Any:
    from sldb.api import TagNamespace

    notes = {
        k: v
        for k, v in (
            base.model_dump(include={"definition", "scope_note", "examples"}) if base is not None else {}
        ).items()
        if v
    }
    notes.update(_notes(legacy[name]) if name in legacy else {})
    return TagNamespace(
        name=name,
        hierarchical=name not in FLAT_NAMESPACES,
        anchored_by=dict(DOMAIN_ANCHOR) if is_domain else None,
        **notes,
    )


def sync_tag_declaration(root: Path, *, apply: bool = True) -> bool:
    """Whether the store's tag declaration is pending (it differs from what it must declare, or a
    legacy ``tag-namespaces.yaml`` is still there); with ``apply``, write it (sldb's
    ``save_declaration``) and delete the legacy file. Idempotent."""
    from sldb.api import DeclaredStore

    root = Path(root)
    store_dir = tag_store(root)
    if store_dir is None:
        return False
    store = DeclaredStore.at(store_dir)
    current = store.load_declaration() if store.declaration_path().is_file() else None
    namespaces, models = wanted_tag_declaration(root, current.tag_namespaces if current is not None else None)
    legacy = root / LEGACY_REGISTRY
    if (
        current is not None
        and current.tag_namespaces == namespaces
        and current.tag_models == models
        and not legacy.is_file()
    ):
        return False
    if apply:
        base = current if current is not None else store.declare()
        store.save_declaration(base.model_copy(update={"tag_namespaces": namespaces, "tag_models": models}))
        legacy.unlink(missing_ok=True)
    return True


_SEEN = "(seen: "


def declared_namespaces(store: Path) -> dict[str, Any]:
    """The namespaces the store declares, by name (``sldb.api.tag_namespaces``)."""
    from sldb.api import TagNamespace, tag_namespaces

    return {item["name"]: TagNamespace(**item) for item in tag_namespaces(store)}


def _anchored(store: Path, namespace: str) -> set[str]:
    from sldb.api import tag_tree

    found: set[str] = set()
    pending = list(tag_tree(store, namespace)["roots"])
    while pending:
        node = pending.pop()
        if node["document"] is not None:
            found.add(node["tag"])
        pending.extend(node["children"])
    return found


def unanchored_tags(root: Path, tags: list[str]) -> list[str]:
    """The tags ``tags`` require (``TagNamespace.required``) that no document anchors, top-down
    and once each; empty without a store or without anchored namespaces."""
    store = tag_store(root)
    declared = declared_namespaces(store) if store is not None else {}
    missing: list[str] = []
    for name, namespace in declared.items():
        own = [str(tag) for tag in tags if str(tag).split(":", 1)[0] == name]
        if namespace.anchored_by is None or not own:
            continue
        anchored = _anchored(store, name)
        for tag in own:
            missing += [need for need in namespace.required(tag) if need not in anchored and need not in missing]
    return missing


def refuse_unanchored_domains(root: Path, tags: list[str]) -> None:
    """Refuse domain tags whose path lacks a written crossroad for some prefix; the message names
    the crossroads to write, top-down. Only a new crossroad needs it: a CrossroadDoc carries no
    tag, so sldb's tag rule (`on_write`) cannot see its parent; tagged documents are refused by
    that rule."""
    missing = [tag.split(":", 1)[1] for tag in unanchored_tags(root, tags)]
    if missing:
        commands = "; ".join(f"deskops atoms crossroad {path} --title ... --content ..." for path in missing)
        raise ValueError(
            f"Write the parent first: no written crossroad for {', '.join(missing)}. Every domain path "
            f"needs a crossroad that describes its children; create them top-down: {commands}"
        )


def tag_findings(root: Path) -> dict[str, dict[str, list[str]]]:
    """The findings of sldb's ``tag_check`` by document path (absolute, as ``str``), split in
    ``namespace`` (an undeclared namespace) and ``anchor`` (a domain path without crossroad),
    with the texts ``atoms validate`` printed before sldb checked them. Empty without a store or
    a declaration. Only the documents the store tracks are checked.
    """
    from sldb.api import tag_check

    store = tag_store(root)
    if store is None or not declared_namespaces(store):
        return {}
    base = Path(root).resolve()
    found: dict[str, dict[str, list[str]]] = {}
    for finding in tag_check(store):
        if not finding.document or _SEEN not in finding.what:
            continue
        seen = json.loads(finding.what.split(_SEEN, 1)[1][:-1])
        record = found.setdefault(str(base / finding.document), {"namespace": [], "anchor": []})
        if "missing" in seen:
            record["anchor"] += [
                f"no written crossroad for domain path '{tag.split(':', 1)[1]}'" for tag in seen["missing"]
            ]
        else:
            record["namespace"] += [
                f"Unknown atom tag namespace '{seen['namespace']}' for tag '{tag}'." for tag in seen["tags"][:1]
            ]
    return found
