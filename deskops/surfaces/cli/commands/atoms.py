"""``deskops atoms`` handler: list and show atoms, check citations, and run atom maintenance verbs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from deskops.operations import DeskopsOperations, DomainTree, add_namespace
from deskops.surfaces.cli.render import render, render_error


class AtomsCLI:
    def run(self, args: Any) -> int:
        root = Path(getattr(args, "root", ".")).resolve()
        operations = DeskopsOperations(root)

        handler = {
            "add-namespace": self._run_add_namespace,
            "validate": self._run_validate,
            "create": self._run_create,
            "delete": self._run_delete,
            "merge": self._run_merge,
            "reorganize": self._run_reorganize,
            "list": self._run_list,
            "citations": self._run_citations,
            "show": self._run_show,
        }.get(args.atoms_command)
        if handler is not None:
            return handler(args, root, operations)
        if args.atoms_command in {"crossroad", "proto", "type", "tree"}:
            return self._run_domain_tree(args, root)
        return 1

    def _run_add_namespace(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        try:
            declared = add_namespace(
                root,
                args.namespace,
                meaning=args.meaning,
                use_when=args.use_when,
                do_not_use_when=args.do_not_use_when,
                examples=list(args.example or []),
            )
        except ValueError as exc:
            print(f"Error: {exc}")
            return 1
        print(f"Added atom tag namespace {args.namespace}")
        print(f"Path: {declared}")
        return 0

    def _run_validate(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        try:
            results = operations.validate_atoms(args.doc_id if not getattr(args, "all", False) else None)
            if getattr(args, "all", False):
                results = _with_domain_checks(results, DomainTree(root, seeder=operations).check())
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}")
            return 1
        invalid = False
        for record in results:
            print(f"Atom: {record['id']}")
            print(f"Path: {record['path']}")
            if record["errors"]:
                invalid = True
                for error in record["errors"]:
                    print(f"- {error}")
            else:
                print("- valid")
        return 1 if invalid else 0

    def _run_create(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        try:
            result = operations.create_atom_from_source(
                args.doc_id,
                five_wh_one_plus=args.five_wh_one_plus,
                title=getattr(args, "title", None),
                tags=list(args.tag or []),
                from_pill=getattr(args, "from_pill", None),
                from_graph=getattr(args, "from_graph", None),
                from_diagram=getattr(args, "from_diagram", None),
                graph_path=getattr(args, "graph", None),
            )
        except (FileNotFoundError, ValueError, FileExistsError, RuntimeError) as exc:
            print(f"Error: {exc}")
            return 1
        print(f"Created atom {result.doc_id}")
        print(f"Path: {result.path}")
        print(f"Source kind: {result.source_kind}")
        print(f"Source selector: {result.source_selector}")
        print(f"Source provenance: {result.provenance}")
        return 0

    def _run_delete(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        try:
            record = operations.delete_atom(
                args.doc_id,
                force=bool(getattr(args, "force", False)),
                reason=getattr(args, "reason", None),
                refs=getattr(args, "ref", None),
            )
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}")
            return 1
        print(f"Deleted atom {record.doc_id}")
        print(f"Path: {record.path}")
        if getattr(args, "reason", None):
            print(f"Reason: {' '.join(str(args.reason).split())}")
            print(
                f"Refs: "
                f"{', '.join(str(ref).strip() for ref in (getattr(args, 'ref', None) or []) if str(ref).strip())}"
            )
        print(f"Store untracked: {'yes' if record.kind == 'atom-untracked' else 'no'}")
        return 0

    def _run_merge(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        try:
            result = operations.merge_atom(
                args.doc_id,
                into_selector=args.into,
                force=bool(getattr(args, "force", False)),
            )
        except (FileNotFoundError, ValueError, FileExistsError, RuntimeError) as exc:
            print(f"Error: {exc}")
            return 1
        print(f"Merged atom {result.source_id} into {result.target_id}")
        print(f"Source path: {result.source_path}")
        print(f"Target path: {result.target_path}")
        print(f"Source kept as redirect stub: {'yes' if result.redirect_kept else 'no'}")
        print(f"Inbound references rewritten: {len(result.rewritten_references)}")
        if result.rewritten_references:
            for item in result.rewritten_references:
                print(f"- {item}")
        if result.ambiguities:
            print("Merge ambiguities acknowledged:")
            for item in result.ambiguities:
                print(f"- {item}")
        return 0

    def _run_reorganize(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        try:
            report = operations.reorganize_atoms(dry_run=bool(getattr(args, "dry_run", False)))
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}")
            return 1
        verb = "Would move" if report["dry_run"] else "Moved"
        print(f"Folder axis: {report['axis']}")
        if not report["moves"]:
            print("No atoms need to move.")
        for move in report["moves"]:
            print(f"{verb} {move['id']}: {move['from']} -> {move['to']}")
        for error in report["errors"]:
            print(f"Skipped: {error}")
        return 1 if report["errors"] else 0

    def _run_list(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        try:
            axis, payloads = operations.list_atoms(getattr(args, "axis_value", None))
        except (FileNotFoundError, ValueError) as exc:
            return render_error(
                str(exc),
                getattr(args, "format", "text"),
                type_name=type(exc).__name__,
                text=f"Error: {exc}",
            )
        return render(
            {"axis": axis, "atoms": payloads},
            getattr(args, "format", "text"),
            lambda _data: _format_atom_list(payloads, axis),
        )

    def _run_citations(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        return _run_citations(args, operations)

    def _run_show(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        args.command = "show"
        args.subject = "atom"
        from deskops.surfaces.cli.commands.operations import OperationsCLI

        return OperationsCLI().run(args)


    def _run_domain_tree(self, args: Any, root: Path) -> int:
        tree = DomainTree(root, seeder=DeskopsOperations(root))
        try:
            if args.atoms_command == "crossroad":
                created = tree.create_crossroad(args.path, title=args.title, content=args.content)
                print(f"Created crossroad {created.doc_id}")
                print(f"Path: {created.path}")
                return 0
            if args.atoms_command == "proto":
                created = tree.create_protoatom(
                    args.doc_id, title=args.title, content=args.content, tags=list(args.tag or [])
                )
                print(f"Created protoatom {created.doc_id}")
                print(f"Path: {created.path}")
                return 0
            if args.atoms_command == "type":
                typed = tree.type_protoatom(
                    args.doc_id,
                    model_name=args.model,
                    doc_id=args.new_id,
                    content_field=args.content_field,
                    data=json.loads(args.data) if args.data else {},
                )
                print(f"Typed protoatom {typed.protoatom_id} as {typed.model} {typed.doc_id}")
                print(f"Path: {typed.path}")
                print(f"Protoatom kept as redirect stub: {typed.protoatom_path}")
                return 0
            report = tree.tree()
        except (FileNotFoundError, FileExistsError, ValueError, RuntimeError) as exc:
            return render_error(
                str(exc),
                getattr(args, "format", "text"),
                type_name=type(exc).__name__,
                text=f"Error: {exc}",
            )
        return render(
            report,
            getattr(args, "format", "text"),
            _format_tree,
        )


def _run_citations(args: Any, operations: DeskopsOperations) -> int:
    """``deskops atoms citations``: list, check (exit 1 on a broken citation) and record them."""
    try:
        report = operations.atoms.atom_citations(write=bool(getattr(args, "write", False)))
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}")
        return 1
    print(f"Citations: {len(report.citations)}")
    for item in report.citations:
        print(f"- {item.path}:{item.line} -> {item.atom_id}")
    if report.broken:
        print(f"Broken citations: {len(report.broken)}")
        for item in report.broken:
            print(f"- {item.path}:{item.line} -> {item.atom_id} (no such atom)")
    if report.orphans:
        print(f"Warning: atoms without a citation: {len(report.orphans)}")
        for atom_id in report.orphans:
            print(f"- {atom_id}")
    if report.written:
        print(f"Graph: {len(report.created)} cited_by relation(s) created, {len(report.removed)} removed.")
        for item in report.created:
            print(f"+ {item}")
        for item in report.removed:
            print(f"- {item}")
    return 1 if getattr(args, "check", False) and report.broken else 0


def _with_domain_checks(results: list[dict[str, Any]], domain: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Add domain-tree errors to atom records and append crossroad and protoatom records."""
    merged = [dict(record, errors=list(record["errors"])) for record in results]
    by_path = {record["path"]: record for record in merged}
    for record in domain:
        if record["path"] in by_path:
            by_path[record["path"]]["errors"].extend(record["errors"])
        else:
            merged.append(record)
    return merged


def _format_atom_list(payloads: list[dict[str, Any]], axis: str | None) -> str:
    lines: list[str] = []
    for payload in payloads:
        label = payload.get("title") or payload["id"]
        if axis:
            values = ",".join(payload.get("axis_values") or []) or "-"
            lines.append(f"{payload['id']} | {label} | {axis}:{values}")
        else:
            lines.append(f"{payload['id']} | {label}")
    return "\n".join(lines)


def _format_tree(report: dict[str, Any]) -> str:
    lines: list[str] = []

    def walk(node: dict[str, Any], depth: int) -> None:
        pad = "  " * depth
        lines.append(f"{pad}{node['path']} — {node['title'] if node['id'] else '(no crossroad)'}")
        for item in node["items"]:
            target = f" -> {item['typed_as']}" if item.get("typed_as") else ""
            lines.append(f"{pad}  · {item['id']}  {item['title']}{target}")
        for child in node["children"]:
            walk(child, depth + 1)

    for node in report["roots"]:
        walk(node, 0)
    if report["orphans"]:
        lines.append("Without a written crossroad:")
        for item in report["orphans"]:
            lines.append(f"  · {item['id']} (domain:{item['domain']})")
    if report["unplaced"]:
        lines.append(f"Without a domain tag: {len(report['unplaced'])} document(s)")
    return "\n".join(lines)
