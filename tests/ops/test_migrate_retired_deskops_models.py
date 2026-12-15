"""`migrate_retired_deskops_models` lists a retired model's documents via `sldb.api.indexed_entries`.

The acceptance test in `tests/acceptance/test_desk_migrate.py` covers the desk being usable
afterwards; this one pins the exact change message, including the relative document paths
`indexed_entries` reports.
"""

from __future__ import annotations

from pathlib import Path


def _forge_retired_model(root: Path, name: str = "RoutineDoc") -> Path:
    """Register `deskops.core.models:<name>` in the store the way a pre-retirement desk has it:
    an entry, a models index, and one tracked document under `desk/routines/`."""
    from sldb.store.io import (
        load_documents_index,
        load_models_index,
        load_store_index,
        save_documents_index,
        save_models_index,
        save_store_index,
    )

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
                "model_ref": f"deskops.core.models:{name}",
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
                "model_ref": f"deskops.core.models:{name}",
                "documents_index": f".sldb/core/documents/{name}.yaml",
                "documents_count": 1,
            }
        ),
    )
    board = next(model for model in index.models if model.name == "BoardDoc")
    board_documents = load_documents_index(root / load_models_index(root / board.models_index).documents_index)
    document = board_documents.documents[0].model_copy(
        update={"name": "routine-x", "path": "desk/routines/routine-x.md"}
    )
    save_documents_index(root / f".sldb/core/documents/{name}.yaml", type(board_documents)(documents=[document]))
    return routine


def test_migrate_retired_deskops_models_reports_untracked_documents(tmp_path: Path, capsys) -> None:
    from deskops.ops.desk_inspection import migrate_retired_deskops_models
    from deskops.surfaces.cli.main import main

    root = tmp_path / "project"
    root.mkdir()
    assert main(["init", str(root)]) == 0
    capsys.readouterr()
    routine = _forge_retired_model(root)
    original = routine.read_bytes()

    changes, failures = migrate_retired_deskops_models(root)

    assert failures == []
    expected = (
        "removed RoutineDoc (retired deskops model; untracked 1 document(s), files preserved:"
        " desk/routines/routine-x.md)"
    )
    assert changes == [expected]
    assert routine.read_bytes() == original
