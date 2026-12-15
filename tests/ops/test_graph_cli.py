from __future__ import annotations

from pathlib import Path

import pytest

from sldb.api import load_derived

from deskops.ops.graph.export import SNAPSHOT_DERIVED_NAME, load_saved_networkx_snapshot, networkx_path_for_snapshot
from deskops.ops.graph.self_reflection import load_saved_self_reflection_report
from deskops.surfaces.cli.main import main

FIXTURE_GRAPH = (
    Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "knowledge_graph" / "static_desk_source_graph.json"
)


def test_graph_neighbors_shows_fixture_node_neighbors(capsys) -> None:
    result = main(
        [
            "graph",
            "neighbors",
            "atom:atom-documents-point-to-atoms",
            "--graph",
            str(FIXTURE_GRAPH),
        ]
    )

    captured = capsys.readouterr()
    assert result == 0
    assert "Node: atom:atom-documents-point-to-atoms (Documents point to atoms)" in captured.out
    assert "Outgoing:\n- none" in captured.out
    assert "doc:docs/knowledge-graph/desk-source-graph-vocabulary.md" in captured.out
    assert "source_file:deskops/materializers/atoms.py" in captured.out
    assert "test_file:tests/test_atom_materialization.py" in captured.out
    assert "references" in captured.out
    assert "implements" in captured.out
    assert "validates" in captured.out


def test_graph_neighbors_reports_missing_graph_file(tmp_path: Path, capsys) -> None:
    graph_path = tmp_path / "missing-graph.json"

    result = main(["graph", "neighbors", "task:any", "--graph", str(graph_path)])

    captured = capsys.readouterr()
    assert result == 1
    assert f"Error: graph snapshot not found: {graph_path}" in captured.out


def test_graph_neighbors_reports_missing_node(capsys) -> None:
    result = main(["graph", "neighbors", "node:missing", "--graph", str(FIXTURE_GRAPH)])

    captured = capsys.readouterr()
    assert result == 1
    assert "Error: graph node not found: node:missing" in captured.out


def test_graph_build_saves_snapshot_as_derived_in_the_store(tmp_path: Path, capsys) -> None:
    write(
        tmp_path / "desk/atoms/atom-existing.md",
        """---
id: atom-existing
title: Existing Atom
five_wh_one_plus: what
tags: []
---

# Existing Atom

## Answer

Existing knowledge.
""",
    )

    result = main(["graph", "build", "--root", str(tmp_path)])

    captured = capsys.readouterr()
    assert result == 0
    assert "Graph snapshot saved as derived: deskops.graph.snapshot" in captured.out
    assert load_derived(tmp_path, SNAPSHOT_DERIVED_NAME) is not None
    assert "nodes" in load_saved_networkx_snapshot(tmp_path)
    assert not (tmp_path / ".sldb_cache").exists()


def test_graph_build_does_not_modify_knowledge_or_legacy_artifacts(
    tmp_path: Path,
    capsys,
) -> None:
    write(
        tmp_path / "desk/atoms/atom-existing.md",
        """---
id: atom-existing
title: Existing Atom
five_wh_one_plus: what
tags: []
---

# Existing Atom

## Answer

Existing knowledge.
""",
    )
    protected = {
        tmp_path / ".sldb/runtime/graphs/knowledge.kg.json": "knowledge snapshot\n",
        tmp_path / ".sldb/runtime/graphs/knowledge.nx.json": "knowledge networkx\n",
        tmp_path / ".sldb/runtime/knowledge_graph.kg.json": "legacy snapshot\n",
        tmp_path / ".sldb/runtime/knowledge_graph.nx.json": "legacy networkx\n",
    }
    for path, content in protected.items():
        write(path, content)

    result = main(["graph", "build", "--root", str(tmp_path)])

    capsys.readouterr()
    assert result == 0
    assert all(path.read_text(encoding="utf-8") == content for path, content in protected.items())


def test_graph_build_resolves_relative_output_from_root(tmp_path: Path, capsys) -> None:
    relative_output = Path("runtime/custom.kg.json")

    result = main(
        [
            "graph",
            "build",
            "--root",
            str(tmp_path),
            "--output",
            str(relative_output),
        ]
    )

    captured = capsys.readouterr()
    output_path = tmp_path / relative_output
    assert result == 0
    assert f"Graph snapshot written: {output_path}" in captured.out
    assert output_path.is_file()
    assert networkx_path_for_snapshot(output_path).is_file()
    assert not (tmp_path / ".sldb_cache").exists()
    assert load_derived(tmp_path, SNAPSHOT_DERIVED_NAME) is None


def test_graph_build_preserves_absolute_output_path(tmp_path: Path, capsys) -> None:
    output_path = tmp_path / "absolute-output" / "deskops.kg.json"

    result = main(
        [
            "graph",
            "build",
            "--root",
            str(tmp_path),
            "--output",
            str(output_path),
        ]
    )

    captured = capsys.readouterr()
    assert result == 0
    assert f"Graph snapshot written: {output_path}" in captured.out
    assert output_path.is_file()
    assert networkx_path_for_snapshot(output_path).is_file()


def test_graph_build_reports_missing_sldb_graph_capability(tmp_path: Path, monkeypatch, capsys) -> None:
    import sldb.api

    monkeypatch.delattr(sldb.api, "GraphSnapshot")

    result = main(["graph", "build", "--root", str(tmp_path)])

    captured = capsys.readouterr()
    assert result == 1
    assert "Error: sldb graph API unavailable (sldb.api.GraphSnapshot)" in captured.out
    assert not (tmp_path / ".sldb_cache").exists()
    assert load_derived(tmp_path, SNAPSHOT_DERIVED_NAME) is None


def test_graph_build_rejects_missing_root(tmp_path: Path, capsys) -> None:
    missing_root = tmp_path / "missing"

    result = main(["graph", "build", "--root", str(missing_root)])

    captured = capsys.readouterr()
    assert result == 1
    assert f"Error: Provided --root is not a valid directory: {missing_root}" in captured.err


def test_graph_missing_reports_clean_fixture(tmp_path: Path, capsys) -> None:
    result = main(["graph", "missing", "--root", str(tmp_path), "--graph", str(FIXTURE_GRAPH)])

    captured = capsys.readouterr()
    assert result == 0
    assert "No missing graph references found." in captured.out


def test_graph_missing_reports_dangling_source_atom(tmp_path: Path, capsys) -> None:
    write(
        tmp_path / "docs/guide.md",
        """# Guide

```yaml
source_atoms:
  - atom-missing
```
""",
    )

    result = main(["graph", "missing", "--root", str(tmp_path)])

    captured = capsys.readouterr()
    assert result == 1
    assert "Missing graph references:" in captured.out
    assert "dangling_source_atom_reference: doc:docs/guide.md -> atom:atom-missing" in captured.out
    assert "provenance: docs/guide.md:line:3:yaml" in captured.out


def test_graph_reflect_writes_runtime_report_from_explicit_graph(tmp_path: Path, capsys) -> None:
    result = main(["graph", "reflect", "--root", str(tmp_path), "--graph", str(FIXTURE_GRAPH)])

    captured = capsys.readouterr()
    assert result == 0
    assert "Self-reflection report saved as derived: deskops.self_reflection.findings" in captured.out
    assert "Findings:" in captured.out
    assert load_saved_self_reflection_report(tmp_path) is not None
    assert (tmp_path / "desk" / "self_reflection_decisions.json").is_file()
    assert not (tmp_path / ".sldb_cache").exists()
    assert not (tmp_path / "desk" / "inbox").exists()
    assert not (tmp_path / "desk" / "drawer").exists()
    assert not (tmp_path / "desk" / "tasks").exists()
    assert not (tmp_path / "desk" / "atoms").exists()


def test_graph_reflect_reports_missing_graph(tmp_path: Path, capsys) -> None:
    graph_path = tmp_path / "missing-graph.json"

    result = main(["graph", "reflect", "--root", str(tmp_path), "--graph", str(graph_path)])

    captured = capsys.readouterr()
    assert result == 1
    assert f"Error: graph snapshot not found: {graph_path}" in captured.out
    assert load_saved_self_reflection_report(tmp_path) is None
    assert not (tmp_path / "desk" / "self_reflection_decisions.json").exists()


def test_graph_reflect_reads_the_project_graph_without_a_build(tmp_path: Path, capsys) -> None:
    _write_live_desk(tmp_path)

    result = main(["graph", "reflect", "--root", str(tmp_path)])

    captured = capsys.readouterr()
    assert result == 0
    assert "Self-reflection report saved as derived: deskops.self_reflection.findings" in captured.out
    assert load_saved_self_reflection_report(tmp_path) is not None
    assert not (tmp_path / ".sldb_cache").exists()


def test_graph_neighbors_reads_the_project_graph_without_a_build(tmp_path: Path, capsys) -> None:
    """No snapshot is built or read: the neighbors are sldb's project graph of the desk."""
    _write_live_desk(tmp_path)

    result = main(["graph", "neighbors", "atom:atom-live", "--root", str(tmp_path)])

    out = capsys.readouterr().out
    assert result == 0
    assert "Node: atom:atom-live (Live Atom)" in out
    assert "- task:desk/tasks/task-live.md (Live task) -> references" in out
    assert main(["graph", "neighbors", "atom:atom-absent", "--root", str(tmp_path)]) == 1
    assert "Error: graph node not found: atom:atom-absent" in capsys.readouterr().out


def _write_live_desk(root: Path) -> None:
    write(
        root / "desk/atoms/atom-live.md",
        "---\nid: atom-live\ntitle: Live Atom\nfive_wh_one_plus: what\ntags: []\n---\n\n# Live Atom\n\n## "
        "Answer\n\nLive.\n",
    )
    write(root / "desk/tasks/task-live.md", "# Live task\n\n## Related Atoms\n\n- atom-live\n")


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_graph_missing_surfaces_an_import_failure_instead_of_masking_it(tmp_path: Path, monkeypatch, capsys) -> None:
    import builtins
    import sys

    real_import = builtins.__import__

    def failing_import(name, *args, **kwargs):
        if name == "deskops.ops.graph.checks":
            raise SyntaxError("broken module")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", failing_import)
    # `_missing` imports through `deskops.operations` (R8, 1c29afc01), whose lazy
    # re-exports resolve with `importlib.import_module`, not `builtins.__import__`:
    # fail that path too, and evict the already-loaded checks module so it would load.
    import importlib

    real_import_module = importlib.import_module

    def failing_import_module(name, *args, **kwargs):
        if name == "deskops.ops.graph.checks":
            raise SyntaxError("broken module")
        return real_import_module(name, *args, **kwargs)

    monkeypatch.setattr(importlib, "import_module", failing_import_module)
    monkeypatch.delitem(sys.modules, "deskops.ops.graph.checks", raising=False)
    assert main(["graph", "missing", "--root", str(tmp_path)]) == 3
    message = capsys.readouterr().err
    assert "GraphMissingCheckError" not in message
    assert "broken module" in message


@pytest.mark.parametrize("status, expected", [("closed", 0), ("open", 1)])
def test_graph_missing_treats_a_closed_issue_as_a_record(tmp_path: Path, capsys, status: str, expected: int) -> None:
    write(
        tmp_path / "desk/drawer/issues/issue-old.md",
        f"""---
status: {status}
---

# Old issue

## Resolution

Refs: desk/tasks/task-gone.md
""",
    )

    result = main(["graph", "missing", "--root", str(tmp_path)])
    out = capsys.readouterr().out

    assert result == expected
    assert "task-gone.md" in out
