"""Domain tree: crossroads order a knowledge base and protoatoms hang from them.

A ``domain:a.b.c`` tag places a document under the path ``a.b.c``. Every prefix
of that path (``a``, ``a.b``, ``a.b.c``) needs a CrossroadDoc with written
content: the system is forced to write the parent before it can describe the
children. Protoatoms are free atoms; typing one into another sldb model keeps it
as a redirect stub whose ``typed_as`` names the typed document.

What one document must satisfy on its own (the form of its id, its tags and its
domain paths, one ``domain:`` tag per protoatom, a crossroad id naming its path)
is a validator of its model in ``deskops.core.models``. The declared namespaces and the
written parents of a domain path are sldb's rule family ``builtin:tag_namespace``
(``deskops.core.atom_tags``: the store declares ``domain`` anchored by ``CrossroadDoc.path``).
What is checked here needs the file tree: the file name of a document and the
target of ``typed_as``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from sldb.api import extract_payload
from sldb.api import render_payload as render_model_markdown

from deskops.core import doc_access
from deskops.core.atom_tags import declared_namespaces, refuse_unanchored_domains, tag_findings, tag_store
from deskops.core.doc_access import ARTIFACT_MODELS, ARTIFACT_PATHS
from deskops.core.models.atom import DOMAIN_NAMESPACE as DOMAIN
from deskops.core.models.atom import AtomDoc, domain_paths
from deskops.core.models.crossroad import CROSSROAD_PREFIX, CrossroadDoc, crossroad_id
from deskops.core.models.protoatom import PROTO_PREFIX, ProtoAtomDoc
from deskops.core.models.registry import MODEL_REFS
from deskops.core.models.validation import check_document, validated

if TYPE_CHECKING:
    from deskops.core.effects import DeskSeeder

__all__ = ["DOMAIN", "PROTO_PREFIX", "CROSSROAD_PREFIX", "domain_paths", "crossroad_id", "DomainTree"]


def read_crossroads(atoms_dir: Path) -> dict[str, dict[str, Any]]:
    """Written crossroads by path. An unreadable or invalid one does not count as written."""
    found: dict[str, dict[str, Any]] = {}
    for file in sorted(atoms_dir.rglob(f"{CROSSROAD_PREFIX}*.md")):
        try:
            payload = extract_payload(CrossroadDoc, file.read_text(encoding="utf-8"))
            CrossroadDoc(**payload)
        except Exception:
            continue
        found[str(payload["path"])] = {**payload, "file": file}
    return found


@dataclass
class Created:
    doc_id: str
    path: Path


@dataclass
class Typed:
    protoatom_id: str
    protoatom_path: Path
    model: str
    doc_id: str
    path: Path


class DomainTree:
    """Crossroads, protoatoms and typing over one repository's desk/atoms."""

    def __init__(self, root: Path, seeder: DeskSeeder | None = None) -> None:
        self.root = Path(root).resolve()
        self._seeder = seeder
        self.desk_root = doc_access.desk_root(self.root)
        self.atoms_dir = self.desk_root / "atoms"

    def create_crossroad(self, path: str, *, title: str, content: str) -> Created:
        doc_access.ensure_workspace(self.root, self._seeder)
        payload = validated(
            CrossroadDoc, {"id": crossroad_id(path), "path": path, "title": title, "content": content}
        ).model_dump(mode="json")
        parent = path.rpartition(".")[0]
        if parent:
            refuse_unanchored_domains(self.root, [f"{DOMAIN}:{parent}"])
        if path in read_crossroads(self.atoms_dir):
            raise FileExistsError(f"A crossroad for '{path}' already exists.")
        return self._create(CrossroadDoc, payload, [f"{DOMAIN}:{path}"])

    def create_protoatom(self, doc_id: str, *, title: str, content: str = "", tags: list[str]) -> Created:
        doc_access.ensure_workspace(self.root, self._seeder)
        tags = list(tags)
        payload = validated(ProtoAtomDoc, {"id": doc_id, "title": title, "content": content, "tags": tags}).model_dump(
            mode="json"
        )
        return self._create(ProtoAtomDoc, payload, tags)

    def type_protoatom(
        self,
        selector: str,
        *,
        model_name: str,
        doc_id: str | None = None,
        content_field: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> Typed:
        """Create the typed document, then turn the protoatom into its redirect stub."""
        doc_access.ensure_workspace(self.root, self._seeder)
        proto_path = self._find_protoatom(selector)
        proto = doc_access.read_doc(proto_path, ProtoAtomDoc)
        if proto.get("typed_as"):
            raise ValueError(f"{proto['id']} was already typed as {proto['typed_as']}.")
        model = self._resolve_model(model_name)
        slug = str(proto["id"]).removeprefix(PROTO_PREFIX)
        target_id = doc_id or f"{model.__name__.removesuffix('Doc').lower()}-{slug}"
        payload = validated(model, self._typed_payload(model, target_id, proto, content_field, data or {})).model_dump(
            mode="json"
        )
        stub = validated(
            ProtoAtomDoc,
            {
                **proto,
                "typed_as": f"{model.__name__}:{target_id}",
                "content": _redirect_content(model.__name__, target_id),
            },
        )
        # Rendered before any write, so a stub that cannot be written never leaves a typed orphan.
        stub_text = render_model_markdown(ProtoAtomDoc, stub.model_dump(mode="json")) + "\n"
        target_path = self._typed_path(model, target_id, list(proto.get("tags") or []))
        self._write_and_track(target_path, model, payload, target_id)
        proto_path.write_text(stub_text, encoding="utf-8")
        return Typed(str(proto["id"]), proto_path, model.__name__, target_id, target_path)

    def check(self) -> list[dict[str, Any]]:
        """Domain-tree errors per document under desk/atoms. The namespace and domain-parent
        errors are the findings of sldb's tag family (``tag_findings``), so only documents the
        store tracks have them; the parent of a crossroad (which carries no tag) is read from
        sldb's ``tag_tree``. Without a store neither is checked."""
        findings = tag_findings(self.root)
        unwritten = self._crossroads_without_parent()
        records: list[dict[str, Any]] = []
        for path in self._desk_atom_files():
            found = findings.get(str(path), {"namespace": [], "anchor": []})
            if path.name.startswith(CROSSROAD_PREFIX):
                doc_id, errors = self._check_crossroad(path, unwritten)
            elif path.name.startswith(PROTO_PREFIX):
                doc_id, errors = self._check_protoatom(path, found["namespace"] + found["anchor"])
            else:
                doc_id, errors = path.stem, list(found["anchor"])
            records.append({"id": doc_id, "path": str(path), "errors": errors})
        return records

    def _desk_atom_files(self) -> list[Path]:
        """Atoms, crossroads and protoatoms under desk/atoms, by their file prefix: a repo's own
        documents there (tutor_apoe's ``branch-*`` taxonomy nodes) have other models."""
        if not self.atoms_dir.is_dir():
            return []
        prefixes = ("atom-", CROSSROAD_PREFIX, PROTO_PREFIX)
        return sorted(path for path in self.atoms_dir.rglob("*.md") if path.name.startswith(prefixes))

    def _crossroads_without_parent(self) -> dict[str, list[str]]:
        """Crossroad path -> the ancestor paths without a written crossroad (``tag_tree``: an
        intermediate node without a document); bridge until sldb H4."""
        from sldb.api import tag_tree

        store = tag_store(self.root)
        namespace = declared_namespaces(store).get(DOMAIN) if store is not None else None
        if namespace is None or namespace.anchored_by is None:
            return {}
        found: dict[str, list[str]] = {}

        def walk(node: dict[str, Any], gaps: list[str]) -> None:
            path = node["tag"].split(":", 1)[1]
            if node["document"] is not None and gaps:
                found[path] = list(gaps)
            below = gaps + ([path] if node["document"] is None else [])
            for child in node["children"]:
                walk(child, below)

        for top in tag_tree(store, DOMAIN)["roots"]:
            walk(top, [])
        return found

    def tree(self) -> dict[str, Any]:
        """Crossroads nested by path, with the atoms and protoatoms hanging from each one.

                The tree, its nodes without a crossroad and the tags no crossroad anchors are sldb's
                ``tag_tree`` of ``domain`` (each node's ``used_by``); deskops only adds the titles, read
                from the index (``indexed_payloads``), and the documents without a domain tag. A store
                that does not declare ``domain`` has no tree: its domain tags are all orphans; a desk without
        a store (``deskops desk install``) reads its atoms from their files to say so.
        """
        from sldb.api import indexed_payloads, tag_tree

        store = tag_store(self.root)
        docs = self._tree_documents(store, indexed_payloads)
        hanging = [ref for ref in docs if not ref.startswith("CrossroadDoc:")]
        report = self._tree_report(store, tag_tree, docs, hanging)
        return {
            "roots": [self._tree_node(entry, docs, hanging) for entry in report["roots"]],
            "orphans": self._orphan_items(report, docs, hanging),
            "unplaced": self._unplaced_items(docs, hanging),
        }

    def _tree_documents(self, store, indexed_payloads) -> dict[str, Any]:
        if store is None:
            return self._documents_without_store()
        return {
            f"{row['model']}:{row['name']}": row
            for base in ("CrossroadDoc", "AtomDoc", "ProtoAtomDoc")
            for row in indexed_payloads(store, base)
        }

    def _tree_report(self, store, tag_tree, docs, hanging) -> dict[str, Any]:
        # Without a declared ``domain`` nothing anchors a tag: every domain tag is an orphan.
        declared = store is not None and DOMAIN in declared_namespaces(store)
        if declared:
            return tag_tree(store, DOMAIN)
        return {
            "roots": [],
            "orphans": [
                {"tag": f"{DOMAIN}:{path}", "used_by": [ref]}
                for ref in hanging
                for path in domain_paths(list((docs[ref].get("payload") or {}).get("tags") or []))
            ],
        }

    def _tree_item(self, docs, ref: str, domain: str | None = None) -> dict[str, Any]:
        row = docs[ref]
        payload = row.get("payload") or {}
        found = {
            "id": payload.get("id") or row["name"],
            "title": payload.get("title"),
            "model": row["model"],
            "typed_as": payload.get("typed_as"),
        }
        return {**found, "domain": domain} if domain is not None else found

    def _tree_node(self, entry: dict[str, Any], docs, hanging) -> dict[str, Any]:
        path = entry["tag"].removeprefix(f"{DOMAIN}:")
        anchor = (docs.get(entry["document"] or "") or {}).get("payload") or {}
        return {
            "path": path,
            "id": anchor.get("id"),
            "title": anchor.get("title"),
            "children": [self._tree_node(child, docs, hanging) for child in entry["children"]],
            "items": [self._tree_item(docs, ref, path) for ref in entry["used_by"] if ref in hanging],
        }

    def _orphan_items(self, report, docs, hanging) -> list[dict[str, Any]]:
        return [
            self._tree_item(docs, ref, orphan["tag"].removeprefix(f"{DOMAIN}:"))
            for orphan in report["orphans"]
            for ref in orphan["used_by"]
            if ref in hanging
        ]

    def _unplaced_items(self, docs, hanging) -> list[dict[str, Any]]:
        return [
            self._tree_item(docs, ref)
            for ref in sorted(hanging, key=lambda ref: docs[ref]["path"])
            if not domain_paths(list((docs[ref].get("payload") or {}).get("tags") or []))
        ]

    def _documents_without_store(self) -> dict[str, dict[str, Any]]:
        """The atoms and protoatoms of a desk without a store, as ``indexed_payloads`` rows."""
        found: dict[str, dict[str, Any]] = {}
        for file in self._desk_atom_files():
            if file.name.startswith(CROSSROAD_PREFIX):
                continue
            model = ProtoAtomDoc if file.name.startswith(PROTO_PREFIX) else AtomDoc
            try:
                payload = doc_access.read_doc(file, model)
            except Exception:
                continue
            found[f"{model.__name__}:{file.stem}"] = {
                "model": model.__name__,
                "name": file.stem,
                "path": str(file.relative_to(self.root)),
                "payload": payload,
            }
        return found

    def _create(self, model: type[Any], payload: dict[str, Any], tags: list[str]) -> Created:
        doc_id = str(payload["id"])
        if any(self.atoms_dir.rglob(f"{doc_id}.md")):
            raise FileExistsError(f"Refusing to overwrite existing document {doc_id}.")
        path = doc_access.atom_doc_path(self.root, doc_id, tags)
        self._write_and_track(path, model, payload, doc_id)
        return Created(doc_id, path)

    def _write_and_track(self, path: Path, model: type[Any], payload: dict[str, Any], doc_id: str) -> None:
        doc_access.write_new_doc(self.root, path, model, payload)
        try:
            doc_access.track_created_document(self.root, model, path, doc_id)
        except Exception:
            doc_access.remove_created_file(path)
            raise

    def _find_protoatom(self, selector: str) -> Path:
        matches = [path for path in self.atoms_dir.rglob(f"{PROTO_PREFIX}*.md") if selector in {path.stem, path.name}]
        if not matches:
            raise FileNotFoundError(f"No protoatom '{selector}' under {self.atoms_dir}.")
        if len(matches) > 1:
            raise ValueError(f"Protoatom selector '{selector}' is ambiguous: {', '.join(map(str, matches))}")
        return matches[0]

    def _resolve_model(self, name: str) -> type[Any]:
        from sldb.api import registered_models, resolve_model_ref, store_exists

        store = self.root / ".sldb"
        if store_exists(store):
            entry = next((model for model in registered_models(store) if model.name == name), None)
            if entry is None:
                raise ValueError(f"Model '{name}' is not registered in {store}; register it before typing into it.")
            return resolve_model_ref(entry.model_ref, str(self.root))
        if name in MODEL_REFS:
            return resolve_model_ref(MODEL_REFS[name])
        raise ValueError(f"Unknown model '{name}': there is no local store and it is not a deskops model.")

    def _typed_payload(
        self, model: type[Any], target_id: str, proto: dict[str, Any], content_field: str | None, data: dict[str, Any]
    ) -> dict[str, Any]:
        fields = model.model_fields
        carried = {
            "id": target_id,
            "title": proto.get("title"),
            "tags": list(proto.get("tags") or []),
            "provenance": proto.get("provenance"),
        }
        payload = {name: value for name, value in carried.items() if name in fields and value is not None}
        content = str(proto.get("content") or "")
        target = content_field or ("content" if "content" in fields else None)
        if target is not None:
            if target not in fields:
                raise ValueError(f"{model.__name__} has no field '{target}' to receive the protoatom content.")
            payload[target] = content
        elif content.strip():
            raise ValueError(
                f"{model.__name__} has no 'content' field: pass --content-field to choose where the protoatom "
                "content goes (for AtomDoc, answer)."
            )
        return {**payload, **data}

    def _typed_path(self, model: type[Any], doc_id: str, tags: list[str]) -> Path:
        if model.__name__ == AtomDoc.__name__:
            return doc_access.atom_doc_path(self.root, doc_id, tags)
        artifact = next((key for key, known in ARTIFACT_MODELS.items() if known.__name__ == model.__name__), None)
        folder = Path(ARTIFACT_PATHS[artifact]) if artifact else Path("typed") / model.__name__
        return self.desk_root / folder / f"{doc_id}.md"

    def _check_crossroad(self, path: Path, unwritten: dict[str, list[str]]) -> tuple[str, list[str]]:
        try:
            payload, errors = check_document(
                CrossroadDoc, path.read_text(encoding="utf-8"), invalid="crossroad is invalid"
            )
        except Exception as exc:
            return path.stem, [f"crossroad is invalid: {_first_line(exc)}"]
        doc_id = str(payload.get("id") or path.stem)
        if path.stem != doc_id:
            errors.append(f"filename must match crossroad id '{doc_id}'")
        errors.extend(
            f"no written crossroad for domain path '{gap}'" for gap in unwritten.get(str(payload.get("path") or ""), [])
        )
        return doc_id, errors

    def _check_protoatom(self, path: Path, tag_errors: list[str]) -> tuple[str, list[str]]:
        try:
            payload, errors = check_document(
                ProtoAtomDoc, path.read_text(encoding="utf-8"), invalid="protoatom is invalid"
            )
        except Exception as exc:
            return path.stem, [f"protoatom is invalid: {_first_line(exc)}"]
        doc_id = str(payload.get("id") or path.stem)
        if path.stem != doc_id:
            errors.append(f"filename must match protoatom id '{doc_id}'")
        errors.extend(tag_errors)
        typed_as = str(payload.get("typed_as") or "")
        if typed_as and not any(self.desk_root.rglob(f"{typed_as.split(':', 1)[-1]}.md")):
            errors.append(f"typed_as target not found: {typed_as}")
        return doc_id, errors


def _redirect_content(model_name: str, doc_id: str) -> str:
    return (
        f"Typed as {model_name} {doc_id}. This protoatom is kept as a redirect stub so its id keeps "
        "resolving; its content now lives in the typed document."
    )


def _first_line(exc: Exception) -> str:
    lines = [line.strip() for line in str(exc).splitlines() if line.strip()]
    return " ".join(lines[:3]) if lines else exc.__class__.__name__
