"""`deskops desk migrate` on a store that still declares a retired deskops model.

RoutineDoc (and its sibling primitives) no longer exists in `deskops.models`, but desks
created before the retirement still declare it in their store, with documents tracked
under it. Every store read then fails on the unimportable class — including the very
`desk migrate` doctor proposes. Migrate must remove the retired entry (untracking its
documents, whose files stay on disk) so the desk is usable again.
"""

from __future__ import annotations

from pathlib import Path


def _forge_retired_model(root: Path, name: str = "RoutineDoc", *, with_document: bool = True) -> Path:
    """Register `deskops.models:<name>` in the store the way a pre-retirement desk has it:
    an entry, a models index, and (optionally) one tracked document under `desk/routines/`."""
    from sldb.store.io import load_documents_index
    from sldb.store.io import load_models_index
    from sldb.store.io import load_store_index
    from sldb.store.io import save_documents_index
    from sldb.store.io import save_models_index
    from sldb.store.io import save_store_index

    routine = root / "desk" / "routines" / "routine-x.md"
    routine.parent.mkdir(parents=True, exist_ok=True)
    routine.write_text("---\nid: routine-x\n---\n# Routine X\n", encoding="utf-8")

    store = root / ".sldb"
    index = load_store_index(store)
    step = next(model for model in index.models if model.name == "StepDoc")
    index.models.append(
        step.model_copy(
            update={
                "name": name,
                "model_ref": f"deskops.models:{name}",
                "models_index": f".sldb/core/models/{name}.yaml",
                "origin": None,
            }
        )
    )
    save_store_index(store, index)

    step_index = load_models_index(root / step.models_index)
    save_models_index(
        root / f".sldb/core/models/{name}.yaml",
        step_index.model_copy(
            update={
                "name": name,
                "model_ref": f"deskops.models:{name}",
                "documents_index": f".sldb/core/documents/{name}.yaml",
                "documents_count": 1 if with_document else 0,
            }
        ),
    )
    if with_document:
        board = next(model for model in index.models if model.name == "BoardDoc")
        board_documents = load_documents_index(root / load_models_index(root / board.models_index).documents_index)
        document = board_documents.documents[0].model_copy(
            update={"name": "routine-x", "path": "desk/routines/routine-x.md"}
        )
        save_documents_index(
            root / f".sldb/core/documents/{name}.yaml",
            type(board_documents)(documents=[document]),
        )
    return routine


def _registered_names(root: Path) -> set[str]:
    from sldb.store.io import load_store_index

    return {model.name for model in load_store_index(root / ".sldb").models}


def test_desk_migrate_removes_a_retired_routinedoc_and_leaves_the_desk_usable(tmp_path: Path, capsys) -> None:
    from deskops.cli.main import main

    root = tmp_path / "project"
    root.mkdir()
    assert main(["init", str(root)]) == 0
    capsys.readouterr()
    routine = _forge_retired_model(root)
    original = routine.read_bytes()

    # Before: doctor reports the unimportable model and proposes the migrate command.
    assert main(["doctor", "--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "RoutineDoc" in out
    assert f"deskops desk migrate --root {root}" in out

    # Migrate removes the retired entry; the document's file is preserved, untracked.
    assert main(["desk", "migrate", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "removed RoutineDoc" in out
    assert "desk/routines/routine-x.md" in out
    assert "RoutineDoc" not in _registered_names(root)
    assert routine.read_bytes() == original

    # After: the desk is usable again — doctor is clean and message send works.
    assert main(["doctor", "--root", str(root)]) == 0
    capsys.readouterr()
    assert (
        main(
            [
                "message",
                "send",
                "--root",
                str(root),
                "--title",
                "After the migration",
                "--kind",
                "unclear",
                "The desk answered again.",
            ]
        )
        == 0
    )


def test_desk_migrate_removes_a_retired_model_without_documents(tmp_path: Path, capsys) -> None:
    from deskops.cli.main import main

    root = tmp_path / "project"
    root.mkdir()
    assert main(["init", str(root)]) == 0
    capsys.readouterr()
    _forge_retired_model(root, "ConditionDoc", with_document=False)
    assert "ConditionDoc" in _registered_names(root)

    assert main(["desk", "migrate", "--root", str(root)]) == 0
    assert "removed ConditionDoc" in capsys.readouterr().out
    assert "ConditionDoc" not in _registered_names(root)
    assert main(["doctor", "--root", str(root)]) == 0


def test_desk_migrate_on_a_current_desk_removes_nothing(tmp_path: Path, capsys) -> None:
    from deskops.cli.main import main

    root = tmp_path / "project"
    root.mkdir()
    assert main(["init", str(root)]) == 0
    capsys.readouterr()
    before = _registered_names(root)

    assert main(["desk", "migrate", "--root", str(root)]) == 0
    capsys.readouterr()
    assert _registered_names(root) == before


def test_desk_migrate_removes_a_retired_model_the_declaration_names_but_sldb_skipped(tmp_path: Path, capsys) -> None:
    """The real case of UIs/marcado: `.sldb/store.yaml` still declares the retired model,
    and sldb skips it on the next rebuild (`build/model-missing`), so it is declared without
    being registered. Migrate must find it in the declaration and drop it from there."""
    import yaml

    from deskops.cli.main import main

    root = tmp_path / "project"
    root.mkdir()
    assert main(["init", str(root)]) == 0
    capsys.readouterr()
    declaration_path = root / ".sldb" / "store.yaml"
    declaration = yaml.safe_load(declaration_path.read_text(encoding="utf-8"))
    declaration["models"].append({"name": "ChecklistDoc", "model_ref": "deskops.models:ChecklistDoc"})
    declaration.setdefault("include", []).append({"model": "ChecklistDoc", "glob": "desk/primitives/checklists/*.md"})
    declaration_path.write_text(yaml.safe_dump(declaration, sort_keys=False), encoding="utf-8")
    assert "ChecklistDoc" not in _registered_names(root)

    assert main(["desk", "migrate", "--root", str(root)]) == 0
    assert "removed ChecklistDoc" in capsys.readouterr().out
    after = yaml.safe_load(declaration_path.read_text(encoding="utf-8"))
    assert all(m.get("name") != "ChecklistDoc" for m in after["models"])
    assert all(rule.get("model") != "ChecklistDoc" for rule in after.get("include", []))
    assert main(["doctor", "--root", str(root)]) == 0
