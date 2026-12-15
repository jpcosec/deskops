from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from sldb.api import tag_check
from sldb.cli import main as sldb_main
from sldb.store.io import load_documents_index, load_models_index, load_store_index

from deskops.core.atom_tags import sync_tag_declaration
from deskops.surfaces.cli.main import main

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HANGING_ATOM = """---
id: atom-oven-temperature
title: Oven temperature
five_wh_one_plus: what
tags:
- domain:pizzeria
---

# Oven temperature

## Answer

The oven runs at 450 degrees.
"""


def _install_sandbox(root: Path) -> None:
    """A desk without a store (``desk install``): sldb checks nothing there."""
    assert main(["desk", "install", str(root)]) == 0
    _domain_axis(root)


def _domain_axis(root: Path) -> None:
    config = root / "desk" / "config.json"
    data = json.loads(config.read_text(encoding="utf-8")) if config.exists() else {}
    data["atom_folder_axis"] = "domain"
    config.write_text(json.dumps(data), encoding="utf-8")


@pytest.fixture
def desk(lifecycle_desk: Path) -> Path:
    """A desk as ``deskops init`` leaves it: a store declaring the package's namespaces
    (``domain`` anchored by ``CrossroadDoc.path``, value bare)."""
    _domain_axis(lifecycle_desk)
    # lifecycle_desk is built as `deskops init` leaves it, declaration included: nothing to sync.
    assert sync_tag_declaration(lifecycle_desk, apply=False) is False
    return lifecycle_desk


def _atoms(root: Path, *args: str) -> int:
    return main(["atoms", *args, "--root", str(root)])


def _write_pizzeria_tree(root: Path) -> None:
    assert (
        _atoms(root, "crossroad", "pizzeria", "--title", "Pizzería", "--content", "Everything the pizzeria runs.") == 0
    )
    assert _atoms(root, "crossroad", "pizzeria.carta", "--title", "Carta", "--content", "The dishes on the menu.") == 0


def _tracked(store: Path, model: str) -> set[str]:
    entry = next(item for item in load_store_index(store).models if item.name == model)
    models_index = load_models_index(store.parent / entry.models_index)
    return {doc.name for doc in load_documents_index(store.parent / models_index.documents_index).documents}


def test_parents_must_be_written_before_their_children(desk: Path, capsys) -> None:
    tmp_path = desk
    atoms_dir = tmp_path / "desk" / "atoms"

    assert _atoms(tmp_path, "proto", "proto-masa-madre", "--title", "Masa madre", "--tag", "domain:pizzeria.carta") == 1
    err = capsys.readouterr().err
    assert "rules/builtin:tag_namespace:domain" in err and "domain:pizzeria" in err
    assert _atoms(tmp_path, "crossroad", "pizzeria.carta", "--title", "Carta", "--content", "Menu.") == 1
    assert "no written crossroad for pizzeria" in capsys.readouterr().out
    assert _atoms(tmp_path, "crossroad", "pizzeria", "--title", "Pizzería", "--content", "   ") == 1
    assert "must describe its children" in capsys.readouterr().out
    assert not list(atoms_dir.rglob("*.md"))

    _write_pizzeria_tree(tmp_path)
    # The crossroad's path `pizzeria.carta` anchors `domain:pizzeria.carta` (value bare).
    assert capsys.readouterr().out.count("Created crossroad") == 2
    assert (atoms_dir / "pizzeria" / "crossroad-pizzeria.md").exists()
    assert (atoms_dir / "pizzeria" / "carta" / "crossroad-pizzeria--carta.md").exists()
    assert _atoms(tmp_path, "proto", "proto-masa-madre", "--title", "Masa madre", "--tag", "domain:pizzeria.carta") == 0
    assert (atoms_dir / "pizzeria" / "carta" / "proto-masa-madre.md").exists()
    assert _atoms(tmp_path, "crossroad", "pizzeria", "--title", "Again", "--content", "Twice.") == 1


def test_atom_creation_refuses_an_unwritten_domain(desk: Path, capsys) -> None:
    tmp_path = desk
    try:
        code = main(
            [
                "add",
                "atom",
                "--root",
                str(tmp_path),
                "--title",
                "Oven temperature",
                "--five-wh-one-plus",
                "what",
                "--answer",
                "450 degrees.",
                "--tags",
                "domain:pizzeria",
            ]
        )
    except (SystemExit, ValueError):
        code = 1
    assert code != 0
    err = capsys.readouterr().err
    assert "Refused by the store's rules:" in err and "domain:pizzeria" in err
    assert not list((tmp_path / "desk" / "atoms").rglob("atom-oven-temperature.md"))


def _undeclare_namespace(root: Path, name: str) -> None:
    """Drop ``name`` from the store's tag declaration (what a store edited by hand looks like)."""
    from sldb.api import DeclaredStore

    store = DeclaredStore.at(root / ".sldb")
    declaration = store.load_declaration()
    kept = [
        item for item in declaration.tag_namespaces if (item["name"] if isinstance(item, dict) else item.name) != name
    ]
    assert len(kept) < len(declaration.tag_namespaces)
    store.save_declaration(declaration.model_copy(update={"tag_namespaces": kept}))


def _tracked_atoms(root: Path) -> set[str]:
    return _tracked(root / ".sldb", "AtomDoc")


def test_the_tree_is_sldbs_tag_tree_with_titles_and_the_documents_hanging_from_each_crossroad(desk: Path) -> None:
    """``atoms tree`` nests the crossroads as sldb's ``tag_tree`` of ``domain`` does and hangs
    each atom from the crossroad its tag names; an atom without a domain tag is unplaced."""
    from deskops.core.domain_tree import DomainTree

    _write_pizzeria_tree(desk)
    assert _atoms(desk, "proto", "proto-masa-madre", "--title", "Masa madre", "--tag", "domain:pizzeria.carta") == 0
    assert _atoms(desk, "proto", "proto-suelta", "--title", "Suelta", "--tag", "topic:otra") == 0

    tree = DomainTree(desk).tree()
    (root,) = tree["roots"]
    assert (root["path"], root["id"], root["title"], root["items"]) == (
        "pizzeria",
        "crossroad-pizzeria",
        "Pizzería",
        [],
    )
    (carta,) = root["children"]
    assert (carta["path"], carta["title"]) == ("pizzeria.carta", "Carta")
    assert [(item["id"], item["title"], item["domain"]) for item in carta["items"]] == [
        ("proto-masa-madre", "Masa madre", "pizzeria.carta")
    ]
    assert tree["orphans"] == []
    assert [item["id"] for item in tree["unplaced"]] == ["proto-suelta"]


def test_validate_all_reports_atoms_hanging_from_unwritten_paths(desk: Path, capsys) -> None:
    tmp_path = desk
    atom_file = tmp_path / "desk" / "atoms" / "atom-oven-temperature.md"
    atom_file.write_text(HANGING_ATOM, encoding="utf-8")
    # sldb refuses to track an atom whose domain has no written crossroad: `desk update` says
    # which document and which rule, and the store keeps no trace of it.
    assert main(["desk", "update", "--apply", "--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "desk/atoms/atom-oven-temperature.md" in out
    assert "rules/builtin:tag_namespace:domain" in out
    assert "atom-oven-temperature" not in _tracked_atoms(tmp_path)

    # The finding stays reachable for what the store already tracks: an atom tracked under a
    # written tree whose crossroad is later removed.
    _write_pizzeria_tree(tmp_path)
    capsys.readouterr()
    assert main(["desk", "update", "--apply", "--root", str(tmp_path)]) == 0
    assert "atom-oven-temperature" in _tracked_atoms(tmp_path)
    capsys.readouterr()
    assert _atoms(tmp_path, "validate", "--all") == 0, capsys.readouterr().out

    (tmp_path / "desk" / "atoms" / "pizzeria" / "crossroad-pizzeria.md").unlink()
    main(["desk", "update", "--apply", "--root", str(tmp_path)])
    capsys.readouterr()
    assert _atoms(tmp_path, "validate", "--all") == 1
    assert "no written crossroad for domain path 'pizzeria'" in capsys.readouterr().out

    assert (
        _atoms(tmp_path, "crossroad", "pizzeria", "--title", "Pizzería", "--content", "Everything the pizzeria runs.")
        == 0
    )
    capsys.readouterr()
    assert _atoms(tmp_path, "validate", "--all") == 0, capsys.readouterr().out


def test_typing_a_protoatom_creates_the_typed_doc_and_keeps_a_redirect_stub(desk: Path, capsys) -> None:
    tmp_path = desk
    _write_pizzeria_tree(tmp_path)
    assert (
        _atoms(
            tmp_path,
            "proto",
            "proto-masa-madre",
            "--title",
            "Masa madre",
            "--content",
            "Fermented for 48 hours.",
            "--tag",
            "domain:pizzeria.carta",
        )
        == 0
    )
    carta = tmp_path / "desk" / "atoms" / "pizzeria" / "carta"

    assert _atoms(tmp_path, "type", "proto-masa-madre", "--model", "AtomDoc") == 1
    assert "pass --content-field" in capsys.readouterr().out
    assert not (carta / "atom-masa-madre.md").exists()

    assert (
        _atoms(
            tmp_path,
            "type",
            "proto-masa-madre",
            "--model",
            "AtomDoc",
            "--content-field",
            "answer",
            "--data",
            '{"five_wh_one_plus": "what"}',
        )
        == 0
    )
    atom_text = (carta / "atom-masa-madre.md").read_text(encoding="utf-8")
    assert "Fermented for 48 hours." in atom_text and "domain:pizzeria.carta" in atom_text
    stub_text = (carta / "proto-masa-madre.md").read_text(encoding="utf-8")
    assert "typed_as: AtomDoc:atom-masa-madre" in stub_text

    assert _atoms(tmp_path, "type", "proto-masa-madre", "--model", "AtomDoc", "--content-field", "answer") == 1
    assert "already typed" in capsys.readouterr().out
    assert _atoms(tmp_path, "validate", "--all") == 0, capsys.readouterr().out

    capsys.readouterr()
    assert _atoms(tmp_path, "tree") == 0
    tree = capsys.readouterr().out
    assert "pizzeria — Pizzería" in tree and "  pizzeria.carta — Carta" in tree
    assert "atom-masa-madre  Masa madre" in tree
    assert "proto-masa-madre  Masa madre -> AtomDoc:atom-masa-madre" in tree


def test_domain_tree_documents_are_tracked_in_the_store(tmp_path: Path) -> None:
    _install_sandbox(tmp_path)
    assert sldb_main(["stores", "init", "--path", str(tmp_path)]) == 0
    store = tmp_path / ".sldb"
    for model in ("AtomDoc", "ProtoAtomDoc", "CrossroadDoc"):
        assert (
            sldb_main(["models", "add", f"deskops.core.models:{model}", "--store", str(store), "--pythonpath", str(ROOT)])
            == 0
        )

    _write_pizzeria_tree(tmp_path)
    assert (
        _atoms(
            tmp_path,
            "proto",
            "proto-masa-madre",
            "--title",
            "Masa madre",
            "--content",
            "Fermented for 48 hours.",
            "--tag",
            "domain:pizzeria.carta",
        )
        == 0
    )
    assert (
        _atoms(
            tmp_path,
            "type",
            "proto-masa-madre",
            "--model",
            "AtomDoc",
            "--content-field",
            "answer",
            "--data",
            '{"five_wh_one_plus": "what"}',
        )
        == 0
    )

    assert _tracked(store, "CrossroadDoc") == {"crossroad-pizzeria", "crossroad-pizzeria--carta"}
    assert _tracked(store, "ProtoAtomDoc") == {"proto-masa-madre"}
    assert _tracked(store, "AtomDoc") == {"atom-masa-madre"}


def test_a_desk_without_a_store_checks_no_domain_or_namespace(tmp_path: Path, capsys) -> None:
    """Without a store sldb has nothing to check: deskops does not check either (CC35d resto)."""
    _install_sandbox(tmp_path)
    assert _atoms(tmp_path, "proto", "proto-masa-madre", "--title", "Masa madre", "--tag", "domain:pizzeria.carta") == 0
    assert _atoms(tmp_path, "proto", "proto-libre", "--title", "Libre", "--tag", "undeclared:x") == 0
    assert _atoms(tmp_path, "crossroad", "pizzeria.carta", "--title", "Carta", "--content", "Menu.") == 0
    capsys.readouterr()
    assert _atoms(tmp_path, "validate", "--all") == 0, capsys.readouterr().out


def test_an_atom_with_an_undeclared_namespace_is_an_sldb_finding(desk: Path, capsys) -> None:
    atom_file = desk / "desk" / "atoms" / "atom-oven-temperature.md"
    atom_file.write_text(HANGING_ATOM.replace("- domain:pizzeria", "- undeclared:value"), encoding="utf-8")
    # sldb rejects the track: `desk update --apply` fails naming the document and the rule, and
    # the store does not track the atom.
    assert main(["desk", "update", "--apply", "--root", str(desk)]) == 1
    out = capsys.readouterr().out
    assert "desk/atoms/atom-oven-temperature.md" in out
    assert "rules/builtin:tag_namespace:undeclared" in out
    assert "atom-oven-temperature" not in _tracked_atoms(desk)

    # An atom the store already tracks under a namespace that is later undeclared is a finding.
    atom_file.write_text(HANGING_ATOM.replace("- domain:pizzeria", "- topic:value"), encoding="utf-8")
    assert main(["desk", "update", "--apply", "--root", str(desk)]) == 0
    assert "atom-oven-temperature" in _tracked_atoms(desk)
    _undeclare_namespace(desk, "topic")
    capsys.readouterr()

    codes = {(finding.code, finding.subject.rsplit(":", 1)[-1]) for finding in tag_check(desk / ".sldb")}
    # The namespace's own rule (left in the store by the hand edit) flags the tag.
    assert ("rules/builtin:tag_namespace:topic", "atom-oven-temperature") in codes
    assert _atoms(desk, "validate", "--all") == 1
    assert "Unknown atom tag namespace 'topic' for tag 'topic:value'." in capsys.readouterr().out
    assert _atoms(desk, "proto", "proto-libre", "--title", "Libre", "--tag", "topic:x") == 1
    assert "rules/builtin:tag_namespace:topic" in capsys.readouterr().err


def test_tasks_and_pills_with_undeclared_namespaces_are_not_findings(desk: Path) -> None:
    """``tag_models`` limits the family to atoms and protoatoms: a pill keeps its ``pill-type:``
    tag (none declared) without a finding, and a task carries no flat copy of its model's tags."""
    assert (
        main(
            [
                "add",
                "pill",
                "--root",
                str(desk),
                "--title",
                "Una pill",
                "--summary",
                "s",
                "--what",
                "w",
                "--why",
                "y",
                "--when",
                "n",
                "--where",
                "e",
                "--how",
                "h",
                "--how-not",
                "x",
                "--tags",
                "workspace:desk",
                "pill-type:rule",  # workspace:desk restates the model: dropped
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "add",
                "task",
                "--root",
                str(desk),
                "--title",
                "Una tarea",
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
                "--task-type",
                "task.code",
            ]
        )
        == 0
    )
    texts = [path.read_text(encoding="utf-8") for path in (desk / "desk").rglob("*.md")]
    assert any("pill-type:rule" in text for text in texts)
    assert not any("artifact:task" in text or "workspace:desk" in text for text in texts)

    assert tag_check(desk / ".sldb") == []


def test_desk_update_apply_writes_the_tag_declaration_once(lifecycle_desk: Path, capsys) -> None:
    from sldb.api import DeclaredStore, tag_namespaces

    root = lifecycle_desk
    store = DeclaredStore.at(root / ".sldb")
    # A desk initialized before CC35d resto: lifecycle_desk is built as `deskops init` leaves it
    # today (declaration included), so drop the tag declaration to start from the old state.
    old = store.load_declaration()
    fields = type(old).model_fields
    store.save_declaration(
        old.model_copy(
            update={
                "tag_namespaces": fields["tag_namespaces"].get_default(call_default_factory=True),
                "tag_models": fields["tag_models"].get_default(call_default_factory=True),
            }
        )
    )
    assert main(["desk", "update", "--root", str(root)]) == 1
    assert "- Tag namespace declaration: .sldb/store.yaml is not up to date" in capsys.readouterr().out

    assert main(["desk", "update", "--apply", "--root", str(root)]) == 0
    assert "Declared the tag namespaces in .sldb/store.yaml." in capsys.readouterr().out
    declared = {item["name"]: item for item in tag_namespaces(root / ".sldb")}
    assert declared["domain"]["anchored_by"] == {"model": "CrossroadDoc", "field": "path", "value": "bare"}
    assert store.load_declaration().tag_models == ["AtomDoc", "ProtoAtomDoc", "TaskDoc"]
    text = (root / ".sldb" / "store.yaml").read_text(encoding="utf-8")

    assert main(["desk", "update", "--apply", "--root", str(root)]) == 0
    assert "Desk is up to date." in capsys.readouterr().out
    assert (root / ".sldb" / "store.yaml").read_text(encoding="utf-8") == text

    # The file wins: a namespace added through deskops reaches the declaration.
    assert (
        main(
            [
                "atoms",
                "add-namespace",
                "pattern",
                "--root",
                str(root),
                "--meaning",
                "m",
                "--use-when",
                "u",
                "--do-not-use-when",
                "d",
                "--example",
                "pattern:x",
            ]
        )
        == 0
    )
    assert "pattern" in {item["name"] for item in tag_namespaces(root / ".sldb")}
    capsys.readouterr()
    assert main(["desk", "update", "--root", str(root)]) == 0


def test_task_with_host_tag_raises_no_tag_alert(desk: Path) -> None:
    """A TaskDoc tagged host:robocop2 passes sldb's tag family on the sandbox desk."""
    import subprocess
    import sys

    assert (
        main(
            [
                "add",
                "task",
                "--root",
                str(desk),
                "--title",
                "Host probe",
                "--why",
                "w",
                "--goal",
                "g",
                "--scope",
                "s",
                "--implementation-path",
                "i",
                "--done-when",
                "d",
                "--validation",
                "v",
            ]
        )
        == 0
    )
    (task,) = [p for p in (desk / "desk" / "tasks").glob("task-host-probe*.md")]
    text = task.read_text(encoding="utf-8")
    assert "\ntags: []\n" in text
    task.write_text(text.replace("\ntags: []\n", "\ntags:\n- host:robocop2\n", 1), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "sldb", "stores", "check", "--store", str(desk / ".sldb")],
        capture_output=True,
        text=True,
        cwd=desk,
    )
    assert "tag_namespace" not in result.stdout + result.stderr, result.stdout
