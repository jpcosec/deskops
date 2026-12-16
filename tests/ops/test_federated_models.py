from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from sldb.api import add_model, doc_status, init_relations, init_store, store_links, track_document_file
from sldb.store.io import load_store_index

from deskops.ops.bootstrap import MODEL_REFS
from deskops.ops.desk_seed import seed_desk
from deskops.surfaces.cli.main import main

ROOT = Path(__file__).resolve().parents[2]


def _deskops_model_entries(store_path: Path) -> list:
    return [
        entry
        for entry in load_store_index(store_path).models
        if (entry.model_ref or "").startswith("deskops.core.models:")
    ]


def _stores_check(store_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "sldb", "stores", "check", "--store", str(store_path)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_deskops_init_registers_models_directly_without_linking_the_owner_store(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """From an editable checkout, `init` seeds the models through `install_package`
    like a regular install: no `deskops` link in store.yaml, so listing documents
    with `include_linked` cannot drag the owner store's documents in."""
    monkeypatch.setattr("deskops.surfaces.cli.main.SLDBBootstrap.ensure_machine_ready", lambda self: 0)
    root = tmp_path / "repo"
    root.mkdir()

    assert main(["init", str(root)]) == 0
    capsys.readouterr()

    store = root / ".sldb"
    entries = {entry.name: entry for entry in _deskops_model_entries(store)}

    assert set(entries) == set(MODEL_REFS)
    for name, model_ref in MODEL_REFS.items():
        entry = entries[name]
        assert entry.origin is None
        assert entry.model_ref == model_ref

    assert store_links(store) == []

    check = _stores_check(store)
    assert check.returncode == 0, check.stdout + check.stderr


def test_desk_update_apply_leaves_directly_registered_models_as_they_are(tmp_path: Path, capsys) -> None:
    """Models registered directly by `model_ref` are the expected state (what `init`
    leaves since it stopped linking the owner store): `desk update --apply` neither
    converts them to inherited models nor loses their tracked documents."""
    root = tmp_path / "repo"
    root.mkdir()
    location = init_store(root)
    store = location.store_path
    for model_ref in MODEL_REFS.values():
        add_model(store, model_ref, pythonpath=str(ROOT))
    # The builtin relation models an `init`-seeded store already carries (what
    # `install_package` registers alongside the deskops models).
    init_relations(store, pythonpath=str(ROOT))
    seed_desk(root)
    track_document_file(
        store,
        "BoardDoc",
        root / "desk" / "tasks" / "Board.md",
        name="Board",
        pythonpath=str(ROOT),
    )
    assert doc_status(store, "BoardDoc/Board").status == "ok"

    assert main(["desk", "update", "--root", str(root), "--apply"]) == 0
    capsys.readouterr()

    for name in MODEL_REFS:
        entry = next(entry for entry in load_store_index(store).models if entry.name == name)
        assert entry.origin is None
    assert doc_status(store, "BoardDoc/Board").status == "ok", "the apply keeps tracked documents"

    check = _stores_check(store)
    assert check.returncode == 0, check.stdout + check.stderr

    assert main(["desk", "update", "--root", str(root), "--apply"]) == 0
    assert "Desk is up to date." in capsys.readouterr().out


def test_store_declared_with_legacy_deskops_models_ref_still_loads(tmp_path: Path) -> None:
    """A consumer store still declaring the old form (`model_ref deskops.models:<Doc>`
    plus `path: deskops/models/<file>.py`) keeps loading through the `deskops.models`
    shim, unrewritten: bootstrap does not auto-migrate it (see MIGRATE.md)."""
    from sldb.api import load_registered_model
    from sldb.api import load_store_declaration as load_declaration
    from sldb.api import save_store_declaration as save_declaration

    from deskops.core.models import TaskDoc

    root = tmp_path / "repo"
    root.mkdir()
    store = init_store(root).store_path
    declaration = load_declaration(store)
    declaration.models = [
        {
            "name": "TaskDoc",
            "model_ref": "deskops.models:TaskDoc",
            "path": "deskops/models/task.py",
        }
    ]
    save_declaration(store, declaration)

    build = subprocess.run(
        [sys.executable, "-m", "sldb", "stores", "build", "--store", str(store)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert build.returncode == 0, build.stdout + build.stderr

    check = _stores_check(store)
    assert check.returncode == 0, check.stdout + check.stderr

    registered = load_registered_model(store, "TaskDoc", pythonpath=str(ROOT))
    assert registered.model_type is TaskDoc
    assert registered.entry.model_ref == "deskops.models:TaskDoc"


def test_init_installs_on_a_store_that_declares_the_legacy_deskops_models_refs(tmp_path: Path) -> None:
    """A store (the global registry, say) that still declares `deskops.models:<Doc>` does not
    make `deskops init`/`bootstrap` fail: the package installs on the refs it already declares
    and leaves them as they are (each store migrates on its own, MIGRATE.md)."""
    from sldb.api import DeclaredStore

    from deskops.ops.bootstrap import SLDBBootstrap

    root = tmp_path / "repo"
    root.mkdir()
    store = init_store(root).store_path
    declared = DeclaredStore.at(store)
    declaration = declared.load_declaration()
    declared.save_declaration(
        declaration.model_copy(
            update={"models": [{"name": "TaskDoc", "model_ref": "deskops.models:TaskDoc", "origin": "deskops"}]}
        )
    )

    assert SLDBBootstrap()._install_package(store, seed_views=False) == 0

    refs = {entry["name"]: entry["model_ref"] for entry in DeclaredStore.at(store).load_declaration().models}
    assert refs["TaskDoc"] == "deskops.models:TaskDoc"
    assert refs["BoardDoc"] == "deskops.core.models:BoardDoc"
