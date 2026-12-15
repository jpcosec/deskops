"""``deskops graph`` handler: build, query neighbours, check missing references and reflect on the graph."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deskops.core.errors import UsageError


class GraphCLI:
    def run(self, args: Any) -> int:
        if args.graph_command == "build":
            return self._build(args)
        if args.graph_command == "neighbors":
            return self._neighbors(args)
        if args.graph_command == "missing":
            return self._missing(args)
        if args.graph_command == "reflect":
            return self._reflect(args)
        raise UsageError(f"Unknown graph command: {args.graph_command}")

    def _build(self, args: Any) -> int:
        root = Path(args.root).resolve()
        if not root.exists() or not root.is_dir():
            print(f"Error: graph root is not a directory: {root}")
            return 1

        from deskops.operations import (
            SNAPSHOT_DERIVED_NAME,
            GraphSnapshotCapabilityError,
            networkx_path_for_snapshot,
            write_graph_snapshot,
        )

        try:
            requested_output = Path(args.output) if args.output else None
            if requested_output is not None and not requested_output.is_absolute():
                requested_output = root / requested_output
            # Without --output the snapshot is a derived payload in the store index (no desk
            # file); with --output it is the export file the user asked for, plus its NetworkX sibling.
            output_path = write_graph_snapshot(root, requested_output)

            if output_path is not None:
                from sldb.api import save_graph_snapshot, snapshot_load

                save_graph_snapshot(snapshot_load(output_path), networkx_path_for_snapshot(output_path))

        except GraphSnapshotCapabilityError as exc:
            print(f"Error: {exc}")
            return 1

        if output_path is not None:
            print(f"Graph snapshot written: {output_path}")
        else:
            print(f"Graph snapshot saved as derived: {SNAPSHOT_DERIVED_NAME}")
        return 0

    def _neighbors(self, args: Any) -> int:
        root = Path(args.root).resolve()
        from deskops.operations import GraphReadError, graph_neighbors, graph_view

        graph_path = Path(args.graph).resolve() if args.graph else None
        try:
            neighbors = graph_neighbors(graph_view(root, graph_path), args.id)
        except GraphReadError as exc:
            print(f"Error: {exc}")
            return 1

        self._print_neighbors(args.id, neighbors)
        return 0

    def _missing(self, args: Any) -> int:
        root = Path(args.root).resolve()
        if not root.exists() or not root.is_dir():
            print(f"Error: graph root is not a directory: {root}")
            return 1

        # Imported outside the try: a failing import must surface as itself,
        # not as an unbound name in the except clause.
        from deskops.operations import GraphMissingCheckError, find_missing_graph_references

        graph_path = Path(args.graph).resolve() if args.graph else None
        try:
            findings = find_missing_graph_references(root, graph_path)
        except GraphMissingCheckError as exc:
            print(f"Error: {exc}")
            return 1
        return self._report_missing(findings)

    def _report_missing(self, findings: Any) -> int:
        """Print missing references, archived-record informationals, and the tally."""
        if not findings:
            print("No missing graph references found.")
            return 0
        failing = [finding for finding in findings if not finding.record]
        informational = [finding for finding in findings if finding.record]
        self._print_missing_group("Missing graph references:", failing)
        self._print_missing_group("Informational (archived records):", informational)
        planned = sum(1 for finding in informational if finding.kind == "planned_target")
        print(f"{len(failing)} missing, {len(informational)} informational ({planned} planned_target)")
        return 1 if failing else 0

    def _print_missing_group(self, heading: str, findings: Any) -> None:
        if not findings:
            return
        print(heading)
        for finding in findings:
            self._print_missing_finding(finding)

    def _print_missing_finding(self, finding: Any) -> None:
        print(f"- {finding.kind}: {finding.source_id} -> {finding.target_id}")
        self._print_finding_route(finding)
        print(f"  reason: {finding.reason}")

    @staticmethod
    def _print_finding_route(finding: Any) -> None:
        """The optional role/provenance lines of one missing-reference finding."""
        if finding.role:
            print(f"  role: {finding.role}")
        if finding.provenance_path:
            locator = f":{finding.provenance_locator}" if finding.provenance_locator else ""
            print(f"  provenance: {finding.provenance_path}{locator}")

    def _reflect(self, args: Any) -> int:
        root = Path(args.root).resolve()
        if not root.exists() or not root.is_dir():
            print(f"Error: graph root is not a directory: {root}")
            return 1

        from deskops.operations import (
            REPORT_DERIVED_NAME,
            GraphMissingCheckError,
            GraphReadError,
            build_self_reflection_report,
            graph_view,
            write_self_reflection_report,
        )

        graph_path = Path(args.graph).resolve() if args.graph else None
        try:
            report = build_self_reflection_report(graph_view(root, graph_path))
            output_path = write_self_reflection_report(root, report)
        except (GraphReadError, GraphMissingCheckError) as exc:
            print(f"Error: {exc}")
            return 1

        summary = report["summary"]
        if output_path is not None:
            print(f"Self-reflection report written: {output_path}")
        else:
            print(f"Self-reflection report saved as derived: {REPORT_DERIVED_NAME}")
        print(f"Findings: {summary['finding_count']}")
        print(f"Suppressed duplicates: {summary['suppressed_duplicate_count']}")
        return 0

    def _print_neighbors(self, node_id: str, neighbors: dict[str, Any]) -> None:
        nodes = neighbors["nodes"]
        node = neighbors["node"]
        print(f"Node: {node_id} ({_graph_node_label(node)})")
        print("Outgoing:")
        if neighbors["outgoing"]:
            for edge in neighbors["outgoing"]:
                target = nodes.get(edge["target"], {"id": edge["target"]})
                print(f"- {edge['role']} -> {edge['target']} ({_graph_node_label(target)})")
        else:
            print("- none")

        print("Incoming:")
        if neighbors["incoming"]:
            for edge in neighbors["incoming"]:
                source = nodes.get(edge["source"], {"id": edge["source"]})
                print(f"- {edge['source']} ({_graph_node_label(source)}) -> {edge['role']}")
        else:
            print("- none")


def _graph_node_label(node: dict[str, Any]) -> str:
    return str(node.get("label") or node.get("title") or node.get("id"))
