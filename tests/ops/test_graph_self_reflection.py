from __future__ import annotations

import json
from pathlib import Path

from deskops.ops.graph.checks import GraphMissingFinding
from deskops.ops.graph.self_reflection import (
    DEFAULT_DECISIONS_PATH,
    REPORT_DERIVED_NAME,
    build_self_reflection_report,
    load_saved_self_reflection_report,
    write_self_reflection_report,
)
from deskops.ops.graph.view import read_graph_file as read_graph_snapshot

FIXTURE_GRAPH = Path(__file__).resolve().parents[1] / "fixtures/knowledge_graph/static_desk_source_graph.json"


def test_self_reflection_report_generates_findings_and_writes_runtime_report(tmp_path: Path) -> None:
    snapshot = json.loads(FIXTURE_GRAPH.read_text(encoding="utf-8"))
    snapshot["nodes"].extend(
        [
            {
                "id": "source_file:deskops/unlinked.py",
                "kind": "source_file",
                "label": "Unlinked source",
                "identity": "deskops/unlinked.py",
                "path": "deskops/unlinked.py",
            },
            {
                "id": "diagram:docs/diagrams/example/rendered.md",
                "kind": "diagram",
                "label": "Rendered diagram",
                "identity": "docs/diagrams/example/rendered.md",
                "path": "docs/diagrams/example/rendered.md",
            },
            {
                "id": "diagram:docs/diagrams/example/rendered.mmd",
                "kind": "diagram",
                "label": "Rendered diagram source",
                "identity": "docs/diagrams/example/rendered.mmd",
                "path": "docs/diagrams/example/rendered.mmd",
            },
        ]
    )
    snapshot["edges"].append(
        {
            "source": "task:task-004-create-static-graph-fixture",
            "target": "atom:atom-missing-reflection",
            "role": "references",
            "provenance_path": "desk/tasks/004-create-static-graph-fixture.md",
            "provenance_locator": "Related Atoms",
        }
    )

    graph_path = tmp_path / "graph.json"
    graph_path.write_text(json.dumps(snapshot), encoding="utf-8")
    report = build_self_reflection_report(read_graph_snapshot(graph_path))
    assert write_self_reflection_report(tmp_path, report) is None
    decisions_path = tmp_path / DEFAULT_DECISIONS_PATH

    assert load_saved_self_reflection_report(tmp_path) == report
    assert not (tmp_path / ".sldb_cache").exists()
    assert decisions_path.exists()
    assert json.loads(decisions_path.read_text(encoding="utf-8")) == {
        "allowed_statuses": ["pending", "accepted", "rejected"],
        "decisions": [],
        "report_path": "sldb-derived:deskops.self_reflection.findings",
        "runtime_only": False,
        "schema": "deskops_self_reflection_decisions_v1",
    }
    assert [p.name for p in (tmp_path / "desk").iterdir()] == ["self_reflection_decisions.json"]
    assert report["schema"] == "deskops_self_reflection_report_v2"
    assert report["runtime_only"] is True
    assert report["mutation_policy"] == "review_only_no_source_artifact_mutation"
    assert report["review_loop"] == {
        "decision_storage": {
            "schema": "deskops_self_reflection_decisions_v1",
            "runtime_output_path": "desk/self_reflection_decisions.json",
            "allowed_statuses": ["pending", "accepted", "rejected"],
        },
        "promotion_paths": {
            "task": "accepted finding -> create or promote a desk task when remediation work is clear",
            "question": "accepted finding -> route a desk question when owner intent or source of truth is unclear",
            "atom": "accepted finding -> update or create an atom when the durable knowledge gap is understood",
        },
    }
    assert report["summary"] == {"finding_count": 3, "suppressed_duplicate_count": 0}
    assert report["findings"] == [
        {
            "question_id": "dangling-generated-artifacts",
            "kind": "dangling_generated_artifact",
            "source_id": "diagram:docs/diagrams/example/rendered.md",
            "target_id": "diagram:docs/diagrams/example/rendered.mmd",
            "role": "source_for",
            "provenance_path": "docs/diagrams/example/rendered.md",
            "provenance_locator": "sibling-source:diagram:docs/diagrams/example/rendered.mmd",
            "confidence": "medium",
            "reason": "rendered diagram has a sibling Mermaid source file but no declared graph edge linking them",
            "later_action": "issue_candidate",
            "dedupe_key": "dangling-generated-artifacts:diagram:docs/diagrams/example/rendered.md:"
            "diagram:docs/diagrams/example/rendered.mmd:source_for",
            "promotion_targets": ["task", "question"],
            "duplicate_count": 0,
        },
        {
            "question_id": "missing-atom-references",
            "kind": "dangling_source_atom_reference",
            "source_id": "task:task-004-create-static-graph-fixture",
            "target_id": "atom:atom-missing-reflection",
            "role": "references",
            "provenance_path": "desk/tasks/004-create-static-graph-fixture.md",
            "provenance_locator": "Related Atoms",
            "confidence": "high",
            "reason": "declared atom reference target was not found among graph nodes",
            "later_action": "atom_candidate",
            "dedupe_key": "missing-atom-references:task:task-004-create-static-graph-fixture:"
            "atom:atom-missing-reflection:references",
            "promotion_targets": ["atom", "question"],
            "duplicate_count": 0,
        },
        {
            "question_id": "unlinked-source-files",
            "kind": "unlinked_source_file",
            "source_id": "source_file:deskops/unlinked.py",
            "target_id": None,
            "role": None,
            "provenance_path": "deskops/unlinked.py",
            "provenance_locator": "node:source_file:deskops/unlinked.py",
            "confidence": "medium",
            "reason": "source file has no graph edge connecting it to a desk knowledge surface",
            "later_action": "issue_candidate",
            "dedupe_key": "unlinked-source-files:source_file:deskops/unlinked.py",
            "promotion_targets": ["task", "question"],
            "duplicate_count": 0,
        },
    ]


def test_self_reflection_report_suppresses_duplicate_findings(tmp_path: Path) -> None:
    snapshot = {
        "nodes": [{"id": "task:source", "kind": "task", "label": "Source"}],
        "edges": [
            {
                "source": "task:source",
                "target": "atom:missing",
                "role": "references",
                "provenance_path": "desk/tasks/source.md",
                "provenance_locator": "Related Atoms",
            },
            {
                "source": "task:source",
                "target": "atom:missing",
                "role": "references",
                "provenance_path": "desk/tasks/source.md",
                "provenance_locator": "YAML metadata",
            },
        ],
    }
    missing_findings = [
        GraphMissingFinding(
            kind="dangling_source_atom_reference",
            source_id="task:source",
            target_id="atom:missing",
            reason="declared target was not found among extracted graph nodes",
            role="references",
            provenance_path="desk/tasks/source.md",
            provenance_locator="line:3:yaml",
        )
    ]

    graph_path = tmp_path / "graph.json"
    graph_path.write_text(json.dumps(snapshot), encoding="utf-8")
    report = build_self_reflection_report(read_graph_snapshot(graph_path), missing_findings)

    assert report["summary"] == {"finding_count": 1, "suppressed_duplicate_count": 1}
    assert report["findings"][0]["dedupe_key"] == "missing-atom-references:task:source:atom:missing:references"
    assert report["findings"][0]["promotion_targets"] == ["atom", "question"]
    assert report["findings"][0]["duplicate_count"] == 1


def test_self_reflection_decisions_are_input_preserved_across_reports(tmp_path: Path) -> None:
    """Decisions are recorded by a person/agent and survive re-running reflect: the ledger in
    desk/ keeps its entries instead of being regenerated like the derived findings report."""
    graph_path = tmp_path / "graph.json"
    graph_path.write_text(json.dumps({"nodes": [], "edges": []}), encoding="utf-8")
    report = build_self_reflection_report(read_graph_snapshot(graph_path))
    write_self_reflection_report(tmp_path, report)

    decisions_path = tmp_path / DEFAULT_DECISIONS_PATH
    ledger = json.loads(decisions_path.read_text(encoding="utf-8"))
    ledger["decisions"] = [{"finding": "x", "status": "accepted", "by": "jp"}]
    decisions_path.write_text(json.dumps(ledger), encoding="utf-8")

    write_self_reflection_report(tmp_path, report)

    kept = json.loads(decisions_path.read_text(encoding="utf-8"))
    assert kept["decisions"] == [{"finding": "x", "status": "accepted", "by": "jp"}]
    assert kept["report_path"] == f"sldb-derived:{REPORT_DERIVED_NAME}"


def test_self_reflection_report_with_output_writes_that_export_file(tmp_path: Path) -> None:
    graph_path = tmp_path / "graph.json"
    graph_path.write_text(json.dumps({"nodes": [], "edges": []}), encoding="utf-8")
    report = build_self_reflection_report(read_graph_snapshot(graph_path))
    destination = tmp_path / "exported" / "findings.json"

    assert write_self_reflection_report(tmp_path, report, destination) == destination

    assert json.loads(destination.read_text(encoding="utf-8")) == report
    assert load_saved_self_reflection_report(tmp_path) is None
    ledger = json.loads((tmp_path / DEFAULT_DECISIONS_PATH).read_text(encoding="utf-8"))
    assert ledger["report_path"] == "exported/findings.json"
