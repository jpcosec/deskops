"""Graph self-reflection report: missing and excluded edges over the desk graph, for ``deskops graph reflect``."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from deskops.ops.graph.checks import GraphMissingFinding, find_missing_snapshot_targets
from deskops.ops.graph.view import GraphView, Node

REPORT_SCHEMA = "deskops_self_reflection_report_v2"
DECISIONS_SCHEMA = "deskops_self_reflection_decisions_v1"
REPORT_DERIVED_NAME = "deskops.self_reflection.findings"
REPORT_DERIVED_REF = f"sldb-derived:{REPORT_DERIVED_NAME}"
# The decisions ledger is human/agent input (a person or agent records pending/accepted/
# rejected verdicts in it and `graph reflect` preserves them across runs), so it is kept as a
# real file in the desk, not as a derived payload that a generation change would discard.
DEFAULT_DECISIONS_PATH = Path("desk/self_reflection_decisions.json")

ATOM_REFERENCE_ROLES = {"references", "documents", "specifies", "constrains", "validates"}
SOURCE_LINK_ROLES = {
    "references",
    "documents",
    "specifies",
    "constrains",
    "supports",
    "uses",
    "materializes",
    "implements",
    "validates",
    "tests",
    "violates",
    "invokes",
    "defines",
    "routes",
    "configures",
}
EXCLUDED_SOURCE_PREFIXES = (
    ".sldb/runtime/",
    # sldb's own derived cache (its index/locks): deskops no longer writes there, but sldb
    # still does, and its files are never desk sources worth a finding.
    ".sldb_cache/",
    "tests/fixtures/",
)
EXCLUDED_SOURCE_PARTS = {
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "venv",
}
EXCLUDED_SOURCE_SUFFIXES = (
    ".graph.json",
    ".kgdb.json",
    ".snapshot.json",
)


@dataclass(frozen=True)
class SelfReflectionFinding:
    question_id: str
    kind: str
    source_id: str
    target_id: str | None
    role: str | None
    provenance_path: str
    provenance_locator: str
    confidence: str
    reason: str
    later_action: str
    dedupe_key: str
    promotion_targets: list[str]
    duplicate_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_self_reflection_report(
    snapshot: GraphView,
    missing_findings: list[GraphMissingFinding] | None = None,
) -> dict[str, Any]:
    """Return review-only self-reflection findings for a graph (sldb's project graph, or a ``--graph`` file)."""
    findings = [
        *_missing_atom_reference_findings(snapshot, missing_findings or []),
        *_dangling_generated_artifact_findings(snapshot, missing_findings or []),
        *_unlinked_source_file_findings(snapshot),
    ]
    grouped_findings = _group_duplicate_findings(findings)
    return {
        "schema": REPORT_SCHEMA,
        "runtime_only": True,
        "mutation_policy": "review_only_no_source_artifact_mutation",
        "review_loop": {
            "decision_storage": {
                "schema": DECISIONS_SCHEMA,
                # input ledger file (see DEFAULT_DECISIONS_PATH), not a derived payload
                "runtime_output_path": DEFAULT_DECISIONS_PATH.as_posix(),
                "allowed_statuses": ["pending", "accepted", "rejected"],
            },
            "promotion_paths": {
                "task": "accepted finding -> create or promote a desk task when remediation work is clear",
                "question": "accepted finding -> route a desk question when owner intent or source of truth is unclear",
                "atom": "accepted finding -> update or create an atom when the durable knowledge gap is understood",
            },
        },
        "summary": {
            "finding_count": len(grouped_findings),
            "suppressed_duplicate_count": sum(finding.duplicate_count for finding in grouped_findings),
        },
        "findings": [finding.to_dict() for finding in grouped_findings],
    }


def write_self_reflection_report(
    root: Path,
    report: dict[str, Any],
    output_path: Path | None = None,
) -> Path | None:
    """Save a generated report as a derived payload in the store index, or to ``output_path``
    as an explicit export file. Returns the file path, or ``None`` when derived. The decisions
    ledger (human input) is refreshed alongside either way."""
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        report_ref = output_path.relative_to(root).as_posix() if output_path.is_absolute() else output_path.as_posix()
        destination: Path | None = output_path
    else:
        from sldb.api import save_derived

        save_derived(root, REPORT_DERIVED_NAME, report)
        report_ref = REPORT_DERIVED_REF
        destination = None
    write_self_reflection_decisions_store(root, report_ref=report_ref)
    return destination


def load_saved_self_reflection_report(root: Path) -> dict[str, Any] | None:
    """The saved findings report, or ``None`` when none is current (nothing saved, or the
    index generation moved since it was saved): callers re-run ``graph reflect``."""
    from sldb.api import load_derived

    payload = load_derived(root, REPORT_DERIVED_NAME)
    return payload if isinstance(payload, dict) else None


def write_self_reflection_decisions_store(
    root: Path,
    report_path: Path | str | None = None,
    *,
    report_ref: str | None = None,
    output_path: Path | None = None,
) -> Path:
    """Persist the review-loop decision ledger in the desk (human input, preserved across runs).

    ``report_ref`` names the findings report the ledger belongs to: a desk-relative path for
    an explicit export file, or the ``sldb-derived:`` ref for a derived report."""
    destination = output_path or root / DEFAULT_DECISIONS_PATH
    payload = _read_existing_decisions(destination)
    if report_ref is None:
        if report_path is None:
            raise ValueError("write_self_reflection_decisions_store needs report_path or report_ref")
        report_ref = (
            report_path.relative_to(root).as_posix()
            if isinstance(report_path, Path) and report_path.is_absolute()
            else Path(report_path).as_posix()
        )
    payload.update(
        {
            "schema": DECISIONS_SCHEMA,
            "runtime_only": False,
            "report_path": report_ref,
            "allowed_statuses": ["pending", "accepted", "rejected"],
        }
    )
    payload.setdefault("decisions", [])
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return destination


def _read_existing_decisions(path: Path) -> dict[str, Any]:
    if not path.exists() or not path.is_file():
        return {}
    loaded = json.loads(path.read_text(encoding="utf-8"))
    return loaded if isinstance(loaded, dict) else {}


def _missing_atom_reference_findings(
    snapshot: GraphView,
    missing_findings: list[GraphMissingFinding],
) -> list[SelfReflectionFinding]:
    findings = [_missing_atom_finding_from_snapshot(edge) for edge in _missing_atom_edges(snapshot)]
    findings.extend(
        _missing_atom_finding_from_check(finding)
        for finding in missing_findings
        if finding.kind == "dangling_source_atom_reference" and finding.target_id.startswith("atom:")
    )
    return findings


def _missing_atom_edges(snapshot: GraphView) -> list[dict[str, str]]:
    return [
        edge
        for edge in _snapshot_missing_targets(snapshot)
        if edge.target_id.startswith("atom:") and (edge.role or "") in ATOM_REFERENCE_ROLES
        for edge in [_missing_finding_to_edge(edge)]
    ]


def _snapshot_missing_targets(snapshot: GraphView) -> list[GraphMissingFinding]:
    return find_missing_snapshot_targets(snapshot)


def _missing_finding_to_edge(finding: GraphMissingFinding) -> dict[str, str]:
    return {
        "source_id": finding.source_id,
        "target_id": finding.target_id,
        "role": finding.role or "references",
        "provenance_path": finding.provenance_path or _path_from_node_id(finding.source_id),
        "provenance_locator": finding.provenance_locator or f"edge:{finding.source_id}:{finding.target_id}",
    }


def _missing_atom_finding_from_snapshot(edge: dict[str, str]) -> SelfReflectionFinding:
    return SelfReflectionFinding(
        question_id="missing-atom-references",
        kind="dangling_source_atom_reference",
        source_id=edge["source_id"],
        target_id=edge["target_id"],
        role=edge.get("role"),
        provenance_path=edge["provenance_path"],
        provenance_locator=edge["provenance_locator"],
        confidence="high",
        reason="declared atom reference target was not found among graph nodes",
        later_action="atom_candidate",
        dedupe_key=_dedupe_key("missing-atom-references", edge["source_id"], edge["target_id"], edge.get("role")),
        promotion_targets=["atom", "question"],
    )


def _missing_atom_finding_from_check(finding: GraphMissingFinding) -> SelfReflectionFinding:
    role = finding.role or "references"
    return SelfReflectionFinding(
        question_id="missing-atom-references",
        kind="dangling_source_atom_reference",
        source_id=finding.source_id,
        target_id=finding.target_id,
        role=role,
        provenance_path=finding.provenance_path or _path_from_node_id(finding.source_id),
        provenance_locator=finding.provenance_locator or f"missing:{finding.source_id}:{finding.target_id}",
        confidence="high",
        reason="declared atom reference target was not found among graph nodes",
        later_action="atom_candidate",
        dedupe_key=_dedupe_key("missing-atom-references", finding.source_id, finding.target_id, role),
        promotion_targets=["atom", "question"],
    )


def _dangling_generated_artifact_findings(
    snapshot: GraphView,
    missing_findings: list[GraphMissingFinding],
) -> list[SelfReflectionFinding]:
    findings: list[SelfReflectionFinding] = []
    nodes = snapshot.nodes
    node_ids = {node.id for node in nodes}
    linked_pairs = {
        (edge.source, edge.target)
        for edge in snapshot.edges
        if edge.role in {"references", "generated_from", "materializes", "renders", "source_for"}
    }
    findings.extend(_missing_diagram_findings(snapshot, missing_findings))
    findings.extend(_unlinked_sibling_diagram_findings(nodes, node_ids, linked_pairs))
    return findings


def _missing_diagram_findings(
    snapshot: GraphView, missing_findings: list[GraphMissingFinding]
) -> list[SelfReflectionFinding]:
    findings: list[SelfReflectionFinding] = []
    for finding in [*_snapshot_missing_targets(snapshot), *missing_findings]:
        item = _missing_diagram_finding(finding)
        if item is not None:
            findings.append(item)
    return findings


def _missing_diagram_finding(finding: GraphMissingFinding) -> SelfReflectionFinding | None:
    if not finding.source_id.startswith("diagram:"):
        return None
    if not finding.target_id.startswith("diagram:"):
        return None
    source_path = _path_from_node_id(finding.source_id)
    target_path = _path_from_node_id(finding.target_id)
    if not (source_path.startswith("docs/diagrams/") and source_path.endswith(".md") and target_path.endswith(".mmd")):
        return None
    return SelfReflectionFinding(
        question_id="dangling-generated-artifacts",
        kind="dangling_generated_artifact",
        source_id=finding.source_id,
        target_id=finding.target_id,
        role=finding.role or "references",
        provenance_path=finding.provenance_path or source_path,
        provenance_locator=finding.provenance_locator or f"missing:{finding.source_id}:{finding.target_id}",
        confidence="high",
        reason="rendered diagram declares a source artifact that is missing from the graph snapshot",
        later_action="issue_candidate",
        dedupe_key=_dedupe_key(
            "dangling-generated-artifacts", finding.source_id, finding.target_id, finding.role or "references"
        ),
        promotion_targets=["task", "question"],
    )


def _unlinked_sibling_diagram_findings(nodes, node_ids, linked_pairs) -> list[SelfReflectionFinding]:
    findings: list[SelfReflectionFinding] = []
    for node in nodes:
        item = _unlinked_sibling_finding(node, node_ids, linked_pairs)
        if item is not None:
            findings.append(item)
    return findings


def _unlinked_sibling_finding(node, node_ids, linked_pairs) -> SelfReflectionFinding | None:
    if node.kind != "diagram":
        return None
    path = _node_path(node)
    if not (path.startswith("docs/diagrams/") and path.endswith(".md")):
        return None
    source_id = f"diagram:{path[:-3]}.mmd"
    if source_id not in node_ids or (node.id, source_id) in linked_pairs:
        return None
    return SelfReflectionFinding(
        question_id="dangling-generated-artifacts",
        kind="dangling_generated_artifact",
        source_id=node.id,
        target_id=source_id,
        role="source_for",
        provenance_path=path,
        provenance_locator=f"sibling-source:{source_id}",
        confidence="medium",
        reason="rendered diagram has a sibling Mermaid source file but no declared graph edge linking them",
        later_action="issue_candidate",
        dedupe_key=_dedupe_key("dangling-generated-artifacts", node.id, source_id, "source_for"),
        promotion_targets=["task", "question"],
    )


def _unlinked_source_file_findings(snapshot: GraphView) -> list[SelfReflectionFinding]:
    nodes = snapshot.nodes
    linked_source_ids = _linked_source_ids(snapshot)
    findings: list[SelfReflectionFinding] = []
    for node in nodes:
        if node.kind != "source_file" or node.id in linked_source_ids:
            continue
        path = _node_path(node)
        if _is_excluded_source_path(path):
            continue
        findings.append(
            SelfReflectionFinding(
                question_id="unlinked-source-files",
                kind="unlinked_source_file",
                source_id=node.id,
                target_id=None,
                role=None,
                provenance_path=path,
                provenance_locator=f"node:{node.id}",
                confidence="medium",
                reason="source file has no graph edge connecting it to a desk knowledge surface",
                later_action="issue_candidate",
                dedupe_key=f"unlinked-source-files:{node.id}",
                promotion_targets=["task", "question"],
            )
        )
    return findings


def _linked_source_ids(snapshot: GraphView) -> set[str]:
    linked: set[str] = set()
    for edge in snapshot.edges:
        if edge.role not in SOURCE_LINK_ROLES:
            continue
        for node_id in (edge.source, edge.target):
            if node_id.startswith("source_file:"):
                linked.add(node_id)
    return linked


def _node_path(node: Node) -> str:
    if node.path:
        return str(node.path)
    if isinstance(node.identity, str) and node.identity:
        return node.identity
    return _path_from_node_id(node.id)


def _group_duplicate_findings(findings: list[SelfReflectionFinding]) -> list[SelfReflectionFinding]:
    grouped: dict[str, SelfReflectionFinding] = {}
    duplicate_counts: dict[str, int] = {}
    for finding in sorted(findings, key=lambda item: (item.dedupe_key, item.provenance_path, item.provenance_locator)):
        if finding.dedupe_key not in grouped:
            grouped[finding.dedupe_key] = finding
            duplicate_counts[finding.dedupe_key] = 0
            continue
        duplicate_counts[finding.dedupe_key] += 1
    return [
        SelfReflectionFinding(**{**finding.to_dict(), "duplicate_count": duplicate_counts[finding.dedupe_key]})
        for finding in grouped.values()
    ]


def _dedupe_key(question_id: str, source_id: str, target_id: str | None, role: str | None) -> str:
    return f"{question_id}:{source_id}:{target_id or ''}:{role or ''}"


def _path_from_node_id(node_id: str) -> str:
    return node_id.split(":", 1)[1] if ":" in node_id else node_id


def _is_excluded_source_path(path: str) -> bool:
    parts = Path(path).parts
    if any(part in EXCLUDED_SOURCE_PARTS for part in parts):
        return True
    if any(path.startswith(prefix) for prefix in EXCLUDED_SOURCE_PREFIXES):
        return True
    return any(path.endswith(suffix) for suffix in EXCLUDED_SOURCE_SUFFIXES)


def drift_check_knowledge_surfaces(root: Path) -> list[str]:
    from deskops.ops.graph.checks import find_atom_reference_violations, find_missing_graph_references
    from deskops.ops.graph.view import project_graph_view

    snapshot = project_graph_view(root)
    missing = sorted(
        [*find_missing_graph_references(root), *find_missing_snapshot_targets(snapshot)],
        key=lambda finding: (finding.kind, finding.source_id, finding.target_id),
    )
    report: list[str] = []
    report.extend(_stale_atom_lines(missing))
    report.extend(_dangling_atom_reference_lines(missing))
    report.extend(_unrouted_finding_lines(snapshot, missing))
    report.extend(_atom_reference_lines(root, find_atom_reference_violations))
    from deskops.core.task_policy import scan_task_policy_leaks

    report.extend(_task_policy_leak_lines(root, scan_task_policy_leaks))
    return report


def _finding_loc(finding) -> str:
    return (
        f"{finding.provenance_path}#{finding.provenance_locator}" if finding.provenance_path else finding.source_id
    )


def _stale_atom_lines(missing) -> list[str]:
    return [
        f"stale-atom: {_finding_loc(finding)} declares target {finding.target_id} which no longer resolves"
        for finding in missing
        if finding.source_id.startswith("atom:")
    ]


def _dangling_atom_reference_lines(missing) -> list[str]:
    return [
        f"dangling-atom-reference: {_finding_loc(finding)} points at missing {finding.target_id}"
        for finding in missing
        if finding.target_id.startswith("atom:") and not finding.source_id.startswith("atom:")
    ]


def _unrouted_finding_lines(snapshot, missing) -> list[str]:
    covering_sources = {
        edge.target for edge in snapshot.edges if edge.source.startswith(("atom:", "issue:"))
    }
    return [
        f"unrouted-finding: {_finding_loc(finding)} (missing {finding.target_id}) is not covered by any atom or issue"
        for finding in missing
        if not finding.source_id.startswith(("atom:", "issue:")) and finding.source_id not in covering_sources
    ]


def _atom_reference_lines(root, find_violations) -> list[str]:
    return [
        f"atom-reference: {violation.path}#{violation.locator} {violation.reason}"
        for violation in find_violations(root)
    ]


def _task_policy_leak_lines(root, scan_leaks) -> list[str]:
    return [
        f"task-policy-leak: {leak.path}:{leak.line} repeats global policy phrase "
        f"'{leak.phrase}'; reference desk/rituals/closeout.md or a pill instead"
        for leak in scan_leaks(root)
    ]
