from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sldb.runtime.validation import extract_model_data, render_model_markdown

from deskops.core.atom_tags import add_namespace, axis_folder
from deskops.core.models import AtomDoc

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ATOM_SAMPLE = {
    "title": "Deskops models are sldb documents",
    "id": "atom-deskops-models-are-sldb-documents",
    "five_wh_one_plus": "what",
    "answer": "Deskops persists workflow artifacts as sldb StructuredNLDoc models.",
    "tags": ["system:deskops", "system:sldb", "topic:document-model"],
    "provenance": "",
    "pointers": [],
}


def test_atom_doc_roundtrips_new_single_answer_contract() -> None:
    rendered = render_model_markdown(AtomDoc, ATOM_SAMPLE)
    extracted = extract_model_data(AtomDoc, rendered)

    assert extracted == ATOM_SAMPLE
    assert rendered.startswith(
        "---\nid: atom-deskops-models-are-sldb-documents\ntitle: Deskops models are sldb "
        "documents\nfive_wh_one_plus: what\ntags:\n- system:deskops\n- system:sldb\n- "
        "topic:document-model\nprovenance: ''"
    )
    assert "# atom-xxx, unique identifier" not in rendered
    assert "_Answer the selected 5WH1+ question" not in rendered
    assert "5WH1+: what" not in rendered
    assert "## Answer" in rendered
    assert "## Tags" not in rendered
    assert "Status:" not in rendered
    assert "Materializes Into" not in rendered


def test_atom_doc_rejects_unknown_5wh1_plus_question() -> None:
    invalid = dict(ATOM_SAMPLE)
    invalid["five_wh_one_plus"] = "pattern"

    with pytest.raises(ValueError):
        AtomDoc(**invalid)


def test_atom_doc_rejects_tags_without_namespace() -> None:
    invalid = dict(ATOM_SAMPLE)
    invalid["tags"] = ["deskops"]

    with pytest.raises(ValueError):
        AtomDoc(**invalid)


@pytest.mark.parametrize("tag", ["topic:a..b", "topic:a.", "system:deskops."])
def test_atom_doc_rejects_a_tag_value_with_an_empty_segment(tag: str) -> None:
    """sldb's tag_folder refuses an empty segment (CC35d H3): the atom model never lets one in."""
    invalid = dict(ATOM_SAMPLE)
    invalid["tags"] = [tag]

    with pytest.raises(ValueError, match="empty segment"):
        AtomDoc(**invalid)


def test_atom_doc_keeps_dotted_tag_values() -> None:
    sample = dict(ATOM_SAMPLE)
    sample["tags"] = ["topic:a.b-c.d_e", "layer:document-model", "system:a.1"]

    assert AtomDoc(**sample).tags == sample["tags"]


def test_axis_folder_is_sldb_tag_folder() -> None:
    assert axis_folder("mepu.licitaciones") == Path("mepu/licitaciones")
    assert axis_folder("pizzeria") == Path("pizzeria")
    with pytest.raises(ValueError):
        axis_folder("a..b")


def test_add_namespace_declares_it_with_its_notes_and_rejects_a_duplicate(tmp_path: Path) -> None:
    from sldb.api import tag_namespaces

    from deskops.surfaces.cli.main import CLI

    assert CLI().run(["init", str(tmp_path)]) == 0
    add_namespace(
        tmp_path,
        "pattern",
        meaning="Reusable solution shape.",
        use_when="The atom describes a repeatable solution.",
        do_not_use_when="The atom only mentions a topic.",
        examples=["pattern:roundtrip-validation"],
    )
    declared = {item["name"]: item for item in tag_namespaces(tmp_path / ".sldb")}
    assert declared["pattern"]["definition"] == "Reusable solution shape."
    assert (
        declared["pattern"]["scope_note"]
        == "Use when: The atom describes a repeatable solution. Not when: The atom only mentions a topic."
    )
    assert declared["pattern"]["examples"] == ["pattern:roundtrip-validation"]

    with pytest.raises(ValueError, match="already exists"):
        add_namespace(
            tmp_path, "pattern", meaning="Duplicate.", use_when="Duplicate.", do_not_use_when="Duplicate.", examples=[]
        )


def test_add_namespace_accepts_a_hyphenated_namespace_and_a_numeric_value(tmp_path: Path) -> None:
    """`ruta-critica:1` is a real tag shape in the desks being cleaned: the namespace may
    carry a hyphen and the value may start with a digit, in the declaration and in the model."""
    from sldb.api import tag_namespaces

    from deskops.surfaces.cli.main import CLI

    sample = dict(ATOM_SAMPLE, tags=["ruta-critica:1"])
    assert AtomDoc(**sample).tags == ["ruta-critica:1"]

    assert CLI().run(["init", str(tmp_path)]) == 0
    add_namespace(
        tmp_path,
        "ruta-critica",
        meaning="On the critical path.",
        use_when="The atom blocks the release.",
        do_not_use_when="It is merely related.",
        examples=["ruta-critica:1"],
    )
    declared = {item["name"]: item for item in tag_namespaces(tmp_path / ".sldb")}
    assert declared["ruta-critica"]["definition"] == "On the critical path."
    assert declared["ruta-critica"]["examples"] == ["ruta-critica:1"]


def test_a_new_desk_declares_the_package_namespaces_with_their_notes(tmp_path: Path) -> None:
    from sldb.api import tag_namespaces

    from deskops.surfaces.cli.main import CLI

    assert CLI().run(["init", str(tmp_path)]) == 0
    declared = {item["name"]: item for item in tag_namespaces(tmp_path / ".sldb")}
    assert declared["host"]["hierarchical"] is False
    assert declared["host"]["definition"] == "maquina donde se ejecuta y valida la tarea"
    assert declared["topic"]["hierarchical"] is True
    assert not (tmp_path / "desk" / "atoms" / "tag-namespaces.yaml").exists()


def test_desk_update_moves_a_legacy_registry_into_store_yaml(tmp_path: Path, capsys) -> None:
    """A desk with the old registry file: its entries become SKOS notes in the declaration
    (the file's notes win) and the file stays, because a repo may build from it (tutor_apoe,
    2026-12-15); a second run finds nothing to do."""
    from sldb.api import tag_namespaces

    from deskops.core.atom_tags import sync_tag_declaration
    from deskops.surfaces.cli.main import CLI

    assert CLI().run(["init", str(tmp_path)]) == 0
    registry = tmp_path / "desk" / "atoms" / "tag-namespaces.yaml"
    registry.write_text(
        "namespaces:\n  topic:\n    meaning: Local meaning.\n    examples: [topic:x]\n  recipe:\n    meaning: A "
        "recipe.\n",
        encoding="utf-8",
    )

    assert sync_tag_declaration(tmp_path, apply=False) is True
    assert sync_tag_declaration(tmp_path) is True
    declared = {item["name"]: item for item in tag_namespaces(tmp_path / ".sldb")}
    assert declared["topic"]["definition"] == "Local meaning." and declared["topic"]["examples"] == ["topic:x"]
    assert declared["recipe"]["definition"] == "A recipe."
    assert registry.exists()
    assert sync_tag_declaration(tmp_path, apply=False) is False


def test_desk_update_reports_no_divergence_after_declaring_host(tmp_path: Path, capsys) -> None:
    import subprocess

    from deskops.surfaces.cli.main import CLI

    cli = CLI()
    assert cli.run(["init", str(tmp_path)]) == 0
    assert cli.run(["desk", "update", "--root", str(tmp_path), "--apply"]) == 0
    capsys.readouterr()
    assert cli.run(["desk", "update", "--root", str(tmp_path)]) == 0
    assert "Tag namespace declaration" not in capsys.readouterr().out

    declared = (tmp_path / ".sldb" / "store.yaml").read_text(encoding="utf-8")
    assert "name: host" in declared and "- TaskDoc" in declared

    assert (
        cli.run(
            [
                "add",
                "task",
                "--root",
                str(tmp_path),
                "--title",
                "Host sandbox",
                "--goal",
                "g",
                "--scope",
                "s",
                "--implementation-path",
                "i",
                "--done-when",
                "d",
                "--validation",
                "pytest",
            ]
        )
        == 0
    )
    assert (
        cli.run(
            [
                "edit",
                "task",
                "task-host-sandbox",
                "tags",
                '["workspace:desk", "artifact:task", "host:robocop2"]',
                "--root",
                str(tmp_path),
            ]
        )
        == 0
    )
    task = tmp_path / "desk" / "tasks" / "task-host-sandbox.md"
    assert "host:robocop2" in task.read_text(encoding="utf-8")
    capsys.readouterr()
    assert cli.run(["desk", "update", "--root", str(tmp_path)]) == 0
    assert "Tag namespace declaration" not in capsys.readouterr().out
    checked = subprocess.run(
        ["sldb", "stores", "check", "--store", str(tmp_path / ".sldb")], capture_output=True, text=True
    )
    assert "host:robocop2" not in checked.stdout + checked.stderr, checked.stdout
    assert (
        "tag"
        not in "".join(line for line in checked.stdout.splitlines() if "alert" in line and "doc_" not in line).lower()
    )


def test_desk_update_apply_says_it_merged_and_kept_the_legacy_registry(tmp_path: Path, capsys) -> None:
    """`desk update --apply` merges the legacy file and says it kept it: deskops does not delete a
    file a repo may build from (tutor_apoe, 2026-12-15; mepu asked for the message, 2026-12-14)."""
    from deskops.surfaces.cli.main import CLI

    cli = CLI()
    assert cli.run(["init", str(tmp_path)]) == 0
    registry = tmp_path / "desk" / "atoms" / "tag-namespaces.yaml"
    registry.write_text("namespaces:\n  recipe:\n    meaning: A recipe.\n", encoding="utf-8")
    capsys.readouterr()
    assert cli.run(["desk", "update", "--root", str(tmp_path), "--apply"]) == 0
    out = capsys.readouterr().out
    assert "Merged desk/atoms/tag-namespaces.yaml into .sldb/store.yaml (tag_namespaces); the file is kept" in out
    assert registry.exists()
    assert cli.run(["desk", "update", "--root", str(tmp_path), "--apply"]) == 0
    assert "Merged desk/atoms/tag-namespaces.yaml" not in capsys.readouterr().out
