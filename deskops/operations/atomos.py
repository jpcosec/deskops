"""R5 atoms: the knowledge units and their citations.

Create, merge, delete, validate, citations and tag-namespace declaration.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError
from sldb.api import (
    DeclaredStore,
    RelationDoc,
    TagNamespace,
    select_documents,
    tag_check,
    tag_folder,
    tag_namespaces,
    tag_tree,
)

from ..documents import address
from ..models import ATOM_TYPE_MODELS, AtomDoc, CrossroadDoc, PillDoc, ProtoAtomDoc
from ..models._tags import check_tag_namespace
from ..models.crossroad import CROSSROAD_PREFIX
from ..models.protoatom import PROTO_PREFIX
from ._comun import (
    _candidate_files,
    _config,
    _create_doc,
    _delete_doc,
    _frontmatter,
    _git,
    _graph,
    _has_store,
    _inbound,
    _payload,
    _raw_payload,
    _record_retirement,
    _rel,
    _rewrite_doc,
    _rewrite_inbound,
    _select_file,
    _store,
    _store_tx,
    _tracked_map,
    _validated,
    _validation_lines,
)
from .interface import OperationError, _operation, _slug

TAG_MODELS = ["AtomDoc", "ProtoAtomDoc", "TaskDoc"]
FLAT_NAMESPACES = ("host", "owner", "workspace", "artifact", "source")
CITED_BY = "cited_by"
CITATIONS_DIR = "desk/citations"
CITED_BY_TYPE_NAME = "type-cited_by"
_CITED_ATOM_ID = re.compile(r"^atom-[a-z0-9-]+$")
_COMMENT_CITATION = re.compile(r"# Atom: (\S+)")


def _atoms_dir(root: Path) -> Path:
    return root / "desk" / "atoms"


def _atom_model(path: Path) -> type:
    """The atom model of the file: the typed one when its frontmatter says so."""
    try:
        atom_type = _frontmatter(path).get("atom_type")
    except (OSError, ValueError):
        atom_type = None
    return ATOM_TYPE_MODELS.get(str(atom_type), AtomDoc)


def _atom_axis(root: Path) -> str | None:
    """The configured folder-axis namespace for atoms, or None (flat)."""
    axis = str(_config(root).get("atom_folder_axis") or "").strip()
    if not axis:
        return None
    if _has_store(root):
        names = {item["name"] for item in tag_namespaces(_store(root))}
        if names and axis not in names:
            raise OperationError(
                f"Configured atom_folder_axis '{axis}' is not a registered atom tag namespace. "
                "Register it with 'deskops atoms add-namespace' or fix desk/config.json."
            )
    return axis


def _atom_doc_path(root: Path, doc_id: str, tags: list[str]) -> Path:
    """Path of an atom document: flat, or nested under its folder-axis value folders.

    With a configured ``atom_folder_axis`` namespace, the single ``<axis>:<value>`` tag of
    ``tags`` picks the folder, with dot-separated value segments nested as directories via
    sldb's ``tag_folder``. Raises ``OperationError`` when several axis values are present or
    (through ``_atom_axis``) when the configured axis is not a registered tag namespace; a
    value that cannot name a folder (blank segment or slash) raises ``ValueError``.
    """
    base = _atoms_dir(root)
    axis = _atom_axis(root)
    values = sorted({tag.split(":", 1)[1] for tag in tags if tag.split(":", 1)[0] == axis}) if axis else []
    if len(values) > 1:
        raise OperationError(
            f"Atom carries multiple '{axis}' axis values: {', '.join(values)}. "
            f"The folder axis requires exactly one '{axis}:<value>' tag; "
            "remove the extra axis tags or split the atom."
        )
    return base / tag_folder(values[0]) / f"{doc_id}.md" if values else base / f"{doc_id}.md"


def _atom_payload(
    atom_id: str, title: str, question: str, answer: str, tags: list[str], provenance: str, default_title: str
) -> dict[str, Any]:
    """An atom payload from its parts; ``title`` falls back to ``default_title``."""
    return {
        "id": atom_id,
        "title": title.strip() or default_title,
        "five_wh_one_plus": question,
        "answer": answer,
        "tags": tags,
        "provenance": provenance,
    }


def _write_new_atom(root: Path, atom_id: str, payload: dict[str, Any], tags: list[str]) -> str:
    """Validate and write a new atom document, returning its path."""
    data = _validated(AtomDoc, payload)
    return _create_doc(root, AtomDoc, atom_id, data, _rel(root, _atom_doc_path(root, atom_id, tags)))


def _atom_from_pill(
    root: Path, atom_id: str, pill: str, question: str, title: str, tags: list[str]
) -> tuple[dict[str, Any], str, str]:
    """The payload, source selector and provenance of an atom made from one pill section."""
    field_map = {"what": "what", "why": "why", "how": "how", "how_not": "how_not", "when": "when", "where": "where"}
    field = field_map.get(question)
    if field is None:
        raise OperationError(
            "Atom create from pill only supports questions that map directly to pill sections: what, why, how, "
            "how_not, when, where."
        )
    pill_dirs = [root / "desk" / "contexts", root / "desk" / "drawer" / "pills"]
    pill_path = _select_file(pill_dirs, "pill-*.md", pill, "pill")
    pill_payload = _payload(PillDoc, pill_path)
    answer = str(pill_payload.get(field) or "").strip()
    if not answer:
        raise OperationError(f"Pill section '{field}' is empty; cannot create atom from it.")
    provenance = f"{_rel(root, pill_path)}::{field}"
    heading = str(pill_payload.get("title") or pill_path.stem)
    payload = _atom_payload(
        atom_id, title, question, answer, tags, provenance, f"{heading} — {field.replace('_', ' ').title()}"
    )
    return payload, str(pill_payload.get("id") or pill_path.stem), provenance


def _missing_targets(root: Path) -> list[Any]:
    """The desk graph's declared targets that resolve nowhere and are not plain files."""
    return [item for item in _graph(root).extraction().missing_targets if not _target_is_file(root, item.target_id)]


def _target_is_file(root: Path, target_id: str) -> bool:
    """Whether a missing target names a file inside ``root`` (then it is not missing)."""
    if target_id.startswith("atom:"):
        return False
    prefix, sep, rest = target_id.partition(":")
    relative = rest if sep and "/" not in prefix else target_id
    if not relative or Path(relative).is_absolute():
        return False
    candidate = (root / relative).resolve()
    return root in candidate.parents and candidate.is_file()


def _match_graph_finding(root: Path, finding: str) -> Any:
    """The one graph finding ``SOURCE_ID->TARGET_ID`` names (refusing none or several)."""
    source_id, sep, target_id = finding.partition("->")
    source_id, target_id = source_id.strip(), target_id.strip()
    if not sep or not source_id or not target_id:
        raise OperationError(f"Invalid --from-graph value '{finding}'. Expected SOURCE_ID->TARGET_ID.")
    matches = [
        item for item in _missing_targets(root) if item.source_id == source_id and item.target_id == target_id
    ]
    if not matches:
        raise OperationError(
            f"Graph finding not found for selector {finding}. Run 'deskops graph missing --root {root}' "
            "to inspect available findings."
        )
    if len(matches) > 1:
        kinds = ", ".join(sorted({item.kind for item in matches}))
        raise OperationError(
            f"Graph finding selector {finding} matched multiple findings ({kinds}). Narrow the graph "
            "input so one finding remains."
        )
    return matches[0]


def _atom_from_graph(
    root: Path, atom_id: str, finding: str, question: str, title: str, tags: list[str]
) -> tuple[dict[str, Any], str, str]:
    """The payload, source selector and provenance of an atom made from one graph finding."""
    found = _match_graph_finding(root, finding)
    kind = "dangling_source_atom_reference" if found.target_id.startswith("atom:") else "missing_declared_target"
    path_text = str(found.provenance_path or "").strip()
    locator_text = str(found.provenance_locator or "").strip()
    provenance = f"{path_text}::{locator_text}" if locator_text else path_text
    if not provenance:
        raise OperationError(
            f"Graph finding {finding} does not expose a resolvable provenance path; exact-source atom "
            "creation is blocked."
        )
    lines = [
        f"Graph finding `{kind}` records a missing reference from `{found.source_id}` to "
        f"`{found.target_id}`.",
        "",
        f"- Reason: {found.reason}",
    ]
    if getattr(found, "role", None):
        lines.append(f"- Role: `{found.role}`")
    if found.extractor:
        lines.append(f"- Extractor: `{found.extractor}`")
    lines.append(f"- Provenance: `{provenance}`")
    payload = _atom_payload(
        atom_id,
        title,
        question,
        "\n".join(lines).strip(),
        tags,
        provenance,
        f"Graph finding — {found.source_id} → {found.target_id}",
    )
    return payload, f"{found.source_id}->{found.target_id}", provenance


def _atom_from_diagram(
    root: Path, atom_id: str, diagram: str, question: str, title: str, tags: list[str]
) -> tuple[dict[str, Any], str, str]:
    """The payload, source selector and provenance of an atom made from one diagram source."""
    diagram_path = Path(diagram)
    diagram_path = diagram_path if diagram_path.is_absolute() else (root / diagram_path).resolve()
    if not diagram_path.is_file():
        raise OperationError(f"Diagram source not found: {diagram}")
    relative = _rel(root, diagram_path)
    text = diagram_path.read_text(encoding="utf-8")
    provenance, answer = relative, text.strip()
    if diagram_path.suffix == ".mmd":
        answer = f"```mermaid\n{answer}\n```".strip()
    elif diagram_path.suffix == ".md":
        match = re.search(r"```mermaid\s*\n(?P<body>.*?)\n```", text, flags=re.DOTALL | re.IGNORECASE)
        if match is not None:
            answer = f"```mermaid\n{match.group('body').strip()}\n```".strip()
            provenance = f"{relative}::mermaid:1"
    if not answer:
        raise OperationError(f"Diagram source {diagram} is empty; cannot create atom from it.")
    payload = _atom_payload(
        atom_id,
        title,
        question,
        answer,
        tags,
        provenance,
        f"{diagram_path.stem.replace('-', ' ').replace('_', ' ').title()} — Diagram",
    )
    return payload, relative, provenance


@_operation(writes=True, cli=("atoms", "create"))
def atoms_create(
    doc_id: str,
    *,
    five_wh_one_plus: Literal["what", "why", "how", "how_not", "when", "where", "for_whom"],
    title: str = "",
    tag: list[str] | None = None,
    from_pill: str = "",
    from_graph: str = "",
    from_diagram: str = "",
    root: str = ".",
) -> list[str]:
    """Create one atom from a pill, graph finding, or diagram source, preserving provenance.

    Exactly one of ``from_pill``, ``from_graph`` or ``from_diagram`` is required; anything else
    raises ``OperationError``. The source builder supplies the answer and a provenance string
    (pill ``path::field``, graph source selector with path/locator provenance, or diagram path,
    with ``::mermaid:1`` for a Markdown mermaid block), and the atom is validated and written
    as a new tracked document. Returns report lines with the id, path, source kind, selector
    and provenance. Raises ``OperationError`` when the source is missing, ambiguous, empty,
    unsupported for the question or lacks provenance.
    """
    root_path = Path(root).resolve()
    if len([flag for flag in (from_pill, from_graph, from_diagram) if flag]) != 1:
        raise OperationError("Atom create requires exactly one source: --from-pill, --from-graph, or --from-diagram.")
    atom_id = doc_id.strip()
    tag_list = list(tag or [])
    sources = [
        ("pill", from_pill, _atom_from_pill),
        ("graph", from_graph, _atom_from_graph),
        ("diagram", from_diagram, _atom_from_diagram),
    ]
    kind, selector_arg, builder = next((k, v, b) for k, v, b in sources if v)
    payload, selector, provenance = builder(root_path, atom_id, selector_arg, five_wh_one_plus, title, tag_list)
    path = _write_new_atom(root_path, atom_id, payload, tag_list)
    return [
        f"Created atom {atom_id}",
        f"Path: {path}",
        f"Source kind: {kind}",
        f"Source selector: {selector}",
        f"Source provenance: {provenance}",
    ]


def _atom_conversations(root: Path) -> dict[str, str]:
    """``conversation_ref`` -> atom id of the atoms already on the desk."""
    atoms = _atoms_dir(root)
    found: dict[str, str] = {}
    for path in sorted(atoms.rglob("atom-*.md")) if atoms.is_dir() else []:
        try:
            payload = _payload(AtomDoc, path)
        except OperationError:
            continue
        conv = str(payload.get("conversation_ref") or "").strip()
        if conv:
            found.setdefault(conv, str(payload.get("id") or path.stem))
    return found


@_operation(writes=True, cli=("add", "atom"))
def add_atom(
    *,
    title: str,
    five_wh_one_plus: Literal["what", "why", "how", "how_not", "when", "where", "for_whom"],
    answer: str,
    conv: str = "",
    tags: list[str] | None = None,
    root: str = ".",
) -> list[str]:
    """Create one atom from its title and answer, refusing a repeated conversation reference.

    The id is ``atom-`` plus the slug of ``title``; an empty slug raises ``OperationError``.
    ``conv``, when given, is trimmed and stored as ``conversation_ref`` (no format is enforced
    here) after checking no existing atom on the desk already uses it; a duplicate raises
    ``OperationError``. Validates and writes the atom as a new tracked document and returns
    its id and path lines.
    """
    root_path = Path(root).resolve()
    slug = _slug(title)
    if not slug:
        raise OperationError("add atom needs a --title with at least one letter or digit.")
    atom_id = f"atom-{slug}"
    ref = conv.strip()
    if ref:
        existing = _atom_conversations(root_path).get(ref)
        if existing:
            raise OperationError(f"ya existe {existing} con conversation_ref {ref}")
    tag_list = list(tags or [])
    payload = _atom_payload(atom_id, title, five_wh_one_plus, answer, tag_list, "", title)
    if not payload["provenance"]:
        del payload["provenance"]
    if ref:
        payload["conversation_ref"] = ref
    path = _write_new_atom(root_path, atom_id, payload, tag_list)
    return [f"Created atom {atom_id}", f"Path: {path}"]


def _atom_row(root: Path, path: Path, axis: str | None) -> dict[str, Any] | None:
    """One atom file as a list row: its payload plus path and folder-axis values."""
    try:
        payload = _payload(_atom_model(path), path)
    except OperationError:
        return None
    tags = list(payload.get("tags") or [])
    values = (
        sorted({tag.split(":", 1)[1] for tag in tags if tag.split(":", 1)[0] == axis}) if axis else []
    )
    return {**payload, "path": _rel(root, path), "axis_values": values}


def _conv_listed(thread: str, ref: str) -> bool:
    """Whether ``ref`` belongs to the ``thread`` conversation: equal to it or under ``<thread>/``."""
    return bool(ref) and (ref == thread or ref.startswith(thread + "/"))


@_operation(cli=("list", "atoms"))
def list_atoms(*, conv: str = "", root: str = ".") -> dict[str, Any]:
    """List atoms, optionally only those whose conversation reference belongs to ``conv``.

    Each row is the atom payload plus its desk-relative ``path`` and sorted ``axis_values``
    for the configured folder-axis namespace (empty when flat); unreadable atom files are
    skipped. With ``conv``, keeps only atoms whose ``conversation_ref`` equals the thread or
    starts with ``<thread>/``. Returns ``{"axis": ..., "atoms": [...]}``; raises
    ``OperationError`` when the configured atom folder axis is not a registered namespace.
    """
    root_path = Path(root).resolve()
    axis = _atom_axis(root_path)
    thread = conv.strip()
    atoms = []
    for path in sorted(_candidate_files([_atoms_dir(root_path)], "atom-*.md")):
        row = _atom_row(root_path, path, axis)
        if row is None:
            continue
        if thread and not _conv_listed(thread, str(row.get("conversation_ref") or "").strip()):
            continue
        atoms.append(row)
    return {"axis": axis, "atoms": atoms}


def _merge_tags(target_tags: list[str], source_tags: list[str]) -> list[str]:
    merged: list[str] = []
    for tag in (*target_tags, *source_tags):
        if tag not in merged:
            merged.append(tag)
    return merged


def _merge_appendix(source: dict[str, Any]) -> str:
    """The ``### Merged from`` section the target gains: source metadata plus its answer."""
    source_id = str(source.get("id") or "").strip()
    lines = [f"Merged from atom:{source_id} ({str(source.get('title') or source_id).strip()})."]
    if str(source.get("five_wh_one_plus") or "").strip():
        lines.append(f"Original question: `{source['five_wh_one_plus']}`")
    if str(source.get("provenance") or "").strip():
        lines.append(f"Original provenance: `{source['provenance']}`")
    metadata = "\n".join(f"- {line}" for line in lines)
    return f"### Merged from atom:{source_id}\n\n{metadata}\n\n{str(source.get('answer') or '').strip()}".strip()


def _merge_answers(target: dict[str, Any], source: dict[str, Any]) -> str:
    """The target answer plus the source appendix, unless it already says it."""
    target_answer = str(target.get("answer") or "").strip()
    source_answer = str(source.get("answer") or "").strip()
    if not target_answer:
        return source_answer
    if not source_answer or source_answer == target_answer or source_answer in target_answer:
        return target_answer
    appendix = _merge_appendix(source)
    return target_answer if appendix in target_answer else f"{target_answer}\n\n{appendix}".strip()


def _merge_redirect_answer(source_id: str, target_id: str) -> str:
    return (
        f"This atom has been merged into atom:{target_id}. Use atom:{target_id} instead of expanding "
        f"atom:{source_id} further.\n\n"
        "The original atom is intentionally kept as a redirect stub so the old id remains traceable after "
        "inbound references are reconciled."
    )


def _merge_conflicts(source: dict[str, Any], target: dict[str, Any]) -> list[str]:
    """What the merge cannot decide by itself: today, a ``five_wh_one_plus`` mismatch."""
    source_q = str(source.get("five_wh_one_plus") or "").strip()
    target_q = str(target.get("five_wh_one_plus") or "").strip()
    if source_q and target_q and source_q != target_q:
        return [f"five_wh_one_plus conflict ({source_q} vs {target_q})"]
    return []


@_operation(writes=True, cli=("atoms", "merge"))
def atoms_merge(doc_id: str, *, into: str, force: bool = False, root: str = ".") -> list[str]:
    """Merge one source atom into an existing target atom, rewriting inbound references.

    Validates both atoms and refuses conflicting ``five_wh_one_plus`` values unless ``force``.
    In one store transaction it rewrites inbound references from the source to the target
    (excluding the target), merges the source tags into the target, merges the source answer
    into the target answer (adding a ``### Merged from`` appendix with the source's original
    question and provenance when both answers differ), and rewrites the source as a redirect
    stub pointing to the target so its old id stays traceable. Returns report lines including
    rewritten locations and any forced ambiguities. With ``force`` the target semantics win
    and the original provenance is preserved only in the merged appendix.
    """
    root_path = Path(root).resolve()
    atoms = _atoms_dir(root_path)
    source_path = _select_file([atoms], "atom-*.md", doc_id, "atom")
    target_path = _select_file([atoms], "atom-*.md", into, "atom")
    if source_path == target_path:
        raise OperationError("Atom merge source and target must resolve to different atoms.")
    source_model, target_model = _atom_model(source_path), _atom_model(target_path)
    source, target = _payload(source_model, source_path), _payload(target_model, target_path)
    source_id = str(source.get("id") or source_path.stem)
    target_id = str(target.get("id") or target_path.stem)
    _validated(source_model, source)
    _validated(target_model, target)
    ambiguities = _merge_conflicts(source, target)
    if ambiguities and not force:
        raise OperationError(
            f"Refusing to merge {source_id} into {target_id}; merge is ambiguous: {'; '.join(ambiguities)}. "
            "Re-run with --force to keep the target atom semantics and preserve the source atom as a redirect stub."
        )
    with _store_tx(root_path):
        rewritten = _rewrite_inbound(root_path, source_path, target_path, exclude=(target_path,))
        target["answer"] = _merge_answers(target, source)
        target["tags"] = _merge_tags(list(target.get("tags") or []), list(source.get("tags") or []))
        _rewrite_doc(root_path, target_path, target_model, target)
        source["answer"] = _merge_redirect_answer(source_id, target_id)
        _rewrite_doc(root_path, source_path, source_model, source)
    lines = [
        f"Merged atom {source_id} into {target_id}",
        f"Source path: {source_path}",
        f"Target path: {target_path}",
        "Source kept as redirect stub: yes",
        f"Inbound references rewritten: {len(rewritten)}",
    ]
    lines.extend(f"- {location}" for location in rewritten)
    if ambiguities:
        lines.append("Merge ambiguities acknowledged:")
        lines.extend(f"- {item}" for item in ambiguities)
    return lines


def _ref_resolves(root: Path, ref: str) -> bool:
    """Whether ``ref`` names an existing path or a commit that is an ancestor of HEAD."""
    if (root / ref).exists():
        return True
    if _git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").returncode != 0:
        return False
    return _git(root, "merge-base", "--is-ancestor", ref, "HEAD").returncode == 0


def _delete_reason(reason: str, refs: list[str] | None) -> tuple[str, tuple[str, ...]]:
    """The cleaned retirement reason and refs; a half-given retirement is refused."""
    clean_reason = " ".join((reason or "").split())
    clean_refs = tuple(ref.strip() for ref in refs or [] if ref and ref.strip())
    if not (clean_reason or clean_refs):
        return clean_reason, clean_refs
    if not clean_reason:
        raise OperationError("atoms delete --ref needs a --reason saying why the atom is deleted.")
    if not clean_refs:
        raise OperationError(
            "atoms delete --reason needs at least one --ref naming what replaces or resolves the atom."
        )
    return clean_reason, clean_refs


@_operation(writes=True, cli=("atoms", "delete"))
def atoms_delete(
    doc_id: str, *, force: bool = False, reason: str = "", ref: list[str] | None = None, root: str = "."
) -> list[str]:
    """Delete one atom after checking inbound references.

    ``reason`` and ``ref`` come together: a half-given retirement is refused, and every ref
    must be an existing path or an ancestor commit of HEAD. Inbound references block deletion
    unless ``force`` is set. Deletes the atom from the store and files; when ``reason`` is
    given, records the retirement (path, reason, refs) in ``desk/retirements.jsonl``. Raises
    ``OperationError`` on invalid reason/ref pairs, unresolvable refs or inbound references
    without ``force``; returns report lines.
    """
    root_path = Path(root).resolve()
    clean_reason, clean_refs = _delete_reason(reason, ref)
    if clean_refs:
        unresolved = [item for item in clean_refs if not _ref_resolves(root_path, item)]
        if unresolved:
            raise OperationError(
                f"Unresolvable --ref: {', '.join(unresolved)} (use an ancestor commit or an existing path)."
            )
    path = _select_file([_atoms_dir(root_path)], "atom-*.md", doc_id, "atom")
    atom_id = str(_payload(_atom_model(path), path).get("id") or path.stem)
    inbound = _inbound(root_path, path)
    if inbound and not force:
        joined = "; ".join(inbound)
        raise OperationError(
            f"Refusing to delete {atom_id}; inbound references found: {joined}. Re-run with --force to delete "
            "without rewriting references."
        )
    was_tracked = _rel(root_path, path) in _tracked_map(root_path)
    _delete_doc(root_path, path)
    if clean_reason:
        _record_retirement(root_path, _rel(root_path, path), clean_reason, clean_refs)
    lines = [f"Deleted atom {atom_id}", f"Path: {path}"]
    if clean_reason:
        lines.append(f"Reason: {clean_reason}")
        lines.append(f"Refs: {', '.join(clean_refs)}")
    lines.append(f"Store untracked: {'yes' if was_tracked else 'no'}")
    return lines


def _tag_findings(root: Path) -> dict[str, dict[str, list[str]]]:
    """sldb's tag findings by absolute document path: undeclared namespaces and unanchored domains."""
    if not _has_store(root):
        return {}
    found: dict[str, dict[str, list[str]]] = {}
    for finding in tag_check(_store(root)):
        if not finding.document or "(seen: " not in finding.what:
            continue
        seen = json.loads(finding.what.split("(seen: ", 1)[1][:-1])
        record = found.setdefault(str(root / finding.document), {"namespace": [], "anchor": []})
        if "missing" in seen:
            record["anchor"] += [
                f"no written crossroad for domain path '{tag.split(':', 1)[1]}'" for tag in seen["missing"]
            ]
        else:
            record["namespace"] += [
                f"Unknown atom tag namespace '{seen['namespace']}' for tag '{tag}'." for tag in seen["tags"][:1]
            ]
    return found


def _provenance_ok(root: Path, provenance: str) -> bool:
    """Whether a provenance string resolves: an http(s) URL or an existing path (before ``::``/``#``)."""
    text = provenance.strip()
    if re.match(r"https?://[^/]+", text):
        return True
    candidate = text.split("::", 1)[0].split("#", 1)[0].strip()
    if not candidate:
        return False
    path = Path(candidate)
    return (path if path.is_absolute() else root / path).exists()


def _model_check(model: type, path: Path, *, kind: str, invalid: str) -> tuple[str, dict[str, Any], list[str]]:
    """(id, raw payload, errors) of one file through its model: validation plus the filename check."""
    try:
        payload = _raw_payload(model, path.read_text(encoding="utf-8"))
    except Exception as exc:
        return path.stem, {}, [f"{invalid}: {exc}"]
    try:
        model(**payload)
        errors = []
    except ValidationError as exc:
        errors = _validation_lines(exc)
    doc_id = str(payload.get("id") or path.stem)
    if path.stem != doc_id:
        errors.append(f"filename must match {kind} id '{doc_id}'")
    return doc_id, payload, errors


def _validate_atom(root: Path, path: Path, namespace_errors: list[str]) -> tuple[str, list[str]]:
    """The id and errors of one atom file: model, filename, namespaces and provenance."""
    doc_id, payload, errors = _model_check(_atom_model(path), path, kind="atom", invalid="model validation failed")
    errors.extend(namespace_errors)
    provenance = str(payload.get("provenance") or "").strip()
    if provenance and not _provenance_ok(root, provenance):
        errors.append(f"provenance is not resolvable: {provenance}")
    return doc_id, errors


def _unwritten_parents(root: Path) -> dict[str, list[str]]:
    """Crossroad path -> ancestor paths without a written crossroad (from sldb's domain tag tree)."""
    if not _has_store(root):
        return {}
    declared = {item["name"]: TagNamespace(**item) for item in tag_namespaces(_store(root))}
    namespace = declared.get("domain")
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

    for top in tag_tree(_store(root), "domain")["roots"]:
        walk(top, [])
    return found


def _check_crossroad(path: Path, unwritten: dict[str, list[str]]) -> tuple[str, list[str]]:
    doc_id, payload, errors = _model_check(CrossroadDoc, path, kind="crossroad", invalid="crossroad is invalid")
    errors.extend(
        f"no written crossroad for domain path '{gap}'" for gap in unwritten.get(str(payload.get("path") or ""), [])
    )
    return doc_id, errors


def _check_protoatom(root: Path, path: Path, tag_errors: list[str]) -> tuple[str, list[str]]:
    doc_id, payload, errors = _model_check(ProtoAtomDoc, path, kind="protoatom", invalid="protoatom is invalid")
    errors.extend(tag_errors)
    typed_as = str(payload.get("typed_as") or "")
    if typed_as and not any((root / "desk").rglob(f"{typed_as.split(':', 1)[-1]}.md")):
        errors.append(f"typed_as target not found: {typed_as}")
    return doc_id, errors


def _report_lines(doc_id: str, path: Path, errors: list[str]) -> list[str]:
    lines = [f"Atom: {doc_id}", f"Path: {path}"]
    lines.extend(f"- {error}" for error in errors) if errors else lines.append("- valid")
    return lines


def _validate_paths(root: Path, atom: str, all: bool) -> list[Path]:
    """The atom files to validate: every ``atom-*.md`` with ``all``, else the selected one."""
    atoms = _atoms_dir(root)
    if all:
        return sorted(path for path in atoms.rglob("atom-*.md") if path.is_file()) if atoms.is_dir() else []
    if atom.strip():
        return [_select_file([atoms], "atom-*.md", atom, "atom")]
    raise OperationError("atoms validate needs an atom selector or --all.", fix="atoms validate --all")


def _with_domain_records(
    root: Path, records: list[tuple[str, Path, list[str]]], findings: dict[str, dict[str, list[str]]]
) -> list[tuple[str, Path, list[str]]]:
    """``records`` plus the crossroad/protoatom checks; anchor errors join their atom's record."""
    atoms = _atoms_dir(root)
    by_path = {str(path): errors for _, path, errors in records}
    if not atoms.is_dir():
        return records
    unwritten = _unwritten_parents(root)
    for path in sorted(p for p in atoms.rglob("*.md") if p.name.startswith(("atom-", CROSSROAD_PREFIX, PROTO_PREFIX))):
        found = findings.get(str(path), {"namespace": [], "anchor": []})
        if path.name.startswith(CROSSROAD_PREFIX):
            doc_id, errors = _check_crossroad(path, unwritten)
            records.append((doc_id, path, errors))
        elif path.name.startswith(PROTO_PREFIX):
            doc_id, errors = _check_protoatom(root, path, found["namespace"] + found["anchor"])
            records.append((doc_id, path, errors))
        elif str(path) in by_path:
            by_path[str(path)].extend(found["anchor"])
        else:
            records.append((path.stem, path, list(found["anchor"])))
    return records


@_operation(cli=("atoms", "validate"))
def atoms_validate(atom: str = "", *, all: bool = False, root: str = ".") -> list[str]:
    """Validate one atom (by selector) or every atom and related domain records.

    Each atom is checked through its model, filename/id match, tag-namespace findings and
    provenance resolvability. With ``all``, crossroad documents must exist for domain paths
    (unwritten domain crossroads are reported) and protoatom ``typed_as`` targets must
    resolve; unanchored domain tags are reported on the atom that carries them. Raises
    ``OperationError`` with the full report when any record has errors, else returns the
    report lines.
    """
    root_path = Path(root).resolve()
    findings = _tag_findings(root_path)
    records = [
        (doc_id, path, errors)
        for path in _validate_paths(root_path, atom, all)
        for doc_id, errors in [_validate_atom(root_path, path, findings.get(str(path), {}).get("namespace", []))]
    ]
    if all:
        records = _with_domain_records(root_path, records, findings)
    lines = [line for doc_id, path, errors in records for line in _report_lines(doc_id, path, errors)]
    if any(errors for _, _, errors in records):
        raise OperationError("\n".join(lines))
    return lines


def _docstring_citations(source: str) -> list[tuple[int, str]]:
    """``(line, atom id)`` of each ``Atoms:`` block entry in a module docstring (column 0 ids)."""
    try:
        module = ast.parse(source)
    except (SyntaxError, ValueError):
        return []
    first = module.body[0] if module.body else None
    is_docstring = (
        isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str)
    )
    if not is_docstring:
        return []
    found: list[tuple[int, str]] = []
    in_block = False
    for offset, line in enumerate(first.value.value.split("\n")):
        if not in_block:
            in_block = line.rstrip("\r") == "Atoms:"
            continue
        text = line.rstrip("\r")
        if _CITED_ATOM_ID.match(text) is None:
            in_block = text == "Atoms:"
            continue
        found.append((first.value.lineno + offset, text))
    return found


def _comment_citations(text: str) -> list[tuple[int, str]]:
    """``(line, atom id)`` of each ``# Atom: <id>`` comment whose id is ``atom-<slug>``."""
    found = []
    for number, line in enumerate(text.splitlines(), start=1):
        for match in _COMMENT_CITATION.finditer(line):
            if _CITED_ATOM_ID.match(match.group(1)):
                found.append((number, match.group(1)))
    return found


def _scan_citations(root: Path) -> list[tuple[str, int, str]]:
    """Every ``(file, line, atom)`` citation in the versioned files (``git ls-files``)."""
    try:
        listed = subprocess.run(
            ["git", "ls-files", "-z"], cwd=root, check=True, capture_output=True
        ).stdout.decode("utf-8", "surrogateescape")
    except (OSError, subprocess.CalledProcessError) as exc:
        raise OperationError(f"Cannot list the versioned files of {root} with git ls-files: {exc}") from exc
    citations = []
    for relative in sorted(name for name in listed.split("\0") if name):
        path = root / relative
        if not path.is_file():
            continue
        try:
            text = path.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        found = _docstring_citations(text) if relative.endswith(".py") else _comment_citations(text)
        citations.extend((relative, line, atom_id) for line, atom_id in found)
    return citations


def _atom_ids(root: Path) -> set[str]:
    """The ids of the atoms under ``desk/atoms`` (the file stem when the id cannot be read)."""
    atoms = _atoms_dir(root)
    ids = set()
    for path in sorted(atoms.rglob("atom-*.md")) if atoms.is_dir() else []:
        try:
            ids.add(str(_payload(AtomDoc, path).get("id") or path.stem))
        except OperationError:
            ids.add(path.stem)
    return ids


def _citation_docs(root: Path) -> list[tuple[Path, dict[str, Any]]]:
    """``(path, payload)`` of every tracked ``cited_by`` RelationDoc of the desk's store."""
    if not _has_store(root):
        return []
    found = []
    for row in select_documents(_store(root), {"model": "RelationDoc"}):
        path = root / row["path"]
        if not path.exists():
            continue
        payload = _payload(RelationDoc, path)
        if payload.get("relation_type") == CITED_BY:
            found.append((path, payload))
    return found


def _write_citations(root: Path, wanted: set[tuple[str, str]]) -> tuple[list[str], list[str]]:
    """One ``cited_by`` RelationDoc per valid citation; ``(created, removed)`` as ``file -> atom``."""
    directory = root / CITATIONS_DIR
    existing = {
        (str(payload.get("source_id")), str(payload.get("target_id")).removeprefix("AtomDoc:")): path
        for path, payload in _citation_docs(root)
    }
    created, removed = [], []
    with _store_tx(root) as tx:
        assert tx is not None
        tracked_names = {name for _, name in _tracked_map(root).values()}
        if not (directory / f"{CITED_BY_TYPE_NAME}.md").exists() and CITED_BY_TYPE_NAME not in tracked_names:
            directory.mkdir(parents=True, exist_ok=True)
            tx.create(
                "RelationTypeDoc",
                CITED_BY_TYPE_NAME,
                {
                    "title": "Cited by",
                    "name": CITED_BY,
                    "direction": "directed",
                    "cardinality": "many_to_many",
                    "axis": "PROVENANCE",
                    "source_types": [],
                    "target_types": ["AtomDoc"],
                    "condition": "",
                    "description": (
                        "A versioned file cites an atom: the Atoms: block of a Python module docstring "
                        "or a '# Atom: <id>' comment. Written by `deskops atoms citations --write`."
                    ),
                },
                f"{CITATIONS_DIR}/{CITED_BY_TYPE_NAME}.md",
            )
        for source, atom_id in sorted(wanted - set(existing)):
            digest = hashlib.sha1(f"{source}\0{atom_id}".encode()).hexdigest()[:12]
            name = f"cite-{digest}"
            tx.create(
                "RelationDoc",
                name,
                {
                    "title": f"{source} cites {atom_id}",
                    "source_id": source,
                    "target_id": address("AtomDoc", atom_id),
                    "relation_type": CITED_BY,
                    "condition": "",
                    "attributes": {},
                    "notes": "",
                },
                f"{CITATIONS_DIR}/{name}.md",
            )
            created.append(f"{source} -> {atom_id}")
        for key in sorted(set(existing) - wanted):
            _delete_doc(root, existing[key])
            removed.append(f"{key[0]} -> {key[1]}")
    return created, removed


def _citation_lines(
    citations: list[tuple[str, int, str]], known: set[str]
) -> tuple[list[str], list[tuple[str, int, str]]]:
    """The report lines for ``citations`` plus the ones naming no known atom."""
    broken = [(path, line, atom_id) for path, line, atom_id in citations if atom_id not in known]
    orphans = sorted(known - {atom_id for _, _, atom_id in citations})
    lines = [f"Citations: {len(citations)}"]
    lines.extend(f"- {path}:{line} -> {atom_id}" for path, line, atom_id in citations)
    if broken:
        lines.append(f"Broken citations: {len(broken)}")
        lines.extend(f"- {path}:{line} -> {atom_id} (no such atom)" for path, line, atom_id in broken)
    if orphans:
        lines.append(f"Warning: atoms without a citation: {len(orphans)}")
        lines.extend(f"- {atom_id}" for atom_id in orphans)
    return lines, broken


@_operation(writes=True, cli=("atoms", "citations"))
def atoms_citations(*, check: bool = False, write: bool = False, root: str = ".") -> list[str]:
    """Scan the code -> atom citations of the versioned files; ``--write`` records them in the graph."""
    root_path = Path(root).resolve()
    known = _atom_ids(root_path)
    citations = _scan_citations(root_path)
    lines, broken = _citation_lines(citations, known)
    if write:
        if not _has_store(root_path):
            raise OperationError("atoms citations --write needs the desk's sldb store; run 'deskops init' first.")
        created, removed = _write_citations(
            root_path, {(path, atom_id) for path, _, atom_id in citations if atom_id in known}
        )
        lines.append(f"Graph: {len(created)} cited_by relation(s) created, {len(removed)} removed.")
        lines.extend(f"+ {item}" for item in created)
        lines.extend(f"- {item}" for item in removed)
    if check and broken:
        raise OperationError("\n".join(lines))
    return lines


@_operation(writes=True, cli=("atoms", "add-namespace"), surfaces=("cli",))
def atoms_add_namespace(
    namespace: str,
    *,
    meaning: str,
    use_when: str,
    do_not_use_when: str,
    example: list[str] | None = None,
    root: str = ".",
) -> list[str]:
    """Declare an atom tag namespace, with its meaning and use, in .sldb/store.yaml."""
    root_path = Path(root).resolve()
    name = check_tag_namespace(namespace.strip(), list(example or []))
    if not _has_store(root_path):
        raise OperationError(
            "The desk has no .sldb store to declare the namespace in; run 'deskops init'.", fix=f"init {root}"
        )
    store = DeclaredStore.at(_store(root_path))
    current = store.load_declaration() if store.declaration_path().is_file() else store.declare()
    if any(item.name == name for item in current.tag_namespaces):
        raise OperationError(f"Atom tag namespace '{name}' already exists.")
    use, avoid = use_when.strip(), do_not_use_when.strip()
    parts = (f"Use when: {use}" if use else "", f"Not when: {avoid}" if avoid else "")
    scope = " ".join(part for part in parts if part)
    notes = {"definition": meaning.strip() or None, "scope_note": scope or None, "examples": list(example or [])}
    added = TagNamespace(name=name, hierarchical=name not in FLAT_NAMESPACES, **{k: v for k, v in notes.items() if v})
    store.save_declaration(
        current.model_copy(
            update={
                "tag_namespaces": sorted([*current.tag_namespaces, added], key=lambda item: item.name),
                "tag_models": list(TAG_MODELS),
            }
        )
    )
    return [f"Added atom tag namespace {name}", f"Path: {store.declaration_path()}"]
