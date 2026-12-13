import json
from pathlib import Path

import yaml
from sldb.api.documents.track_document_file import track_document_file

from deskops.ops.bootstrap import SLDBBootstrap
from deskops.ops.desk_seed import seed_desk
from deskops.surfaces.cli.main import CLI


def test_desk_update_command(tmp_path: Path):
    # Setup desk
    cli = CLI()
    assert cli.run(["init", str(tmp_path)]) == 0

    desk_dir = tmp_path / "desk"
    store_dir = tmp_path / ".sldb"

    # Create untracked file
    untracked_path = desk_dir / "tasks" / "task-untracked.md"
    untracked_path.write_text(
        "---\nid: task-untracked\nstatus: draft\ntags: []\n---\n# Untracked\n\n## Rationale\n\n## Goal\n"
    )

    # Create tracked file then modify it to make hash stale
    tracked_path = desk_dir / "tasks" / "task-stale.md"
    tracked_path.write_text("---\nid: task-stale\nstatus: draft\ntags: []\n---\n# Stale\n\n## Rationale\n\n## Goal\n")
    track_document_file(
        store_dir,
        "TaskDoc",
        tracked_path,
        name="task-stale",
        pythonpath=str(Path(__file__).resolve().parents[1]),
        force=True,
    )
    tracked_path.write_text(
        "---\nid: task-stale\nstatus: draft\ntags: []\n---\n# Stale modified\n\n## Rationale\n\n## Goal\n"
    )

    # Unregister a model
    store_idx = store_dir / "core" / "store_index.yaml"
    if not store_idx.exists():
        # Maybe it's json? No, sldb uses yaml for store_index now.
        # But if not, we can just use bootstrap logic.
        store_idx = store_dir / "index.json"
    if store_idx.exists():
        if store_idx.suffix == ".yaml":
            with open(store_idx) as f:
                data = yaml.safe_load(f)
            data["models"] = [m for m in data["models"] if m["name"] != "DeskFAQDoc"]
            with open(store_idx, "w") as f:
                yaml.safe_dump(data, f)
        else:
            with open(store_idx) as f:
                data = json.load(f)
            data["models"] = [m for m in data["models"] if m["name"] != "DeskFAQDoc"]
            with open(store_idx, "w") as f:
                json.dump(data, f)

    # Test update (dry run)
    assert cli.run(["desk", "update", "--root", str(tmp_path)]) == 1

    # Test update apply
    assert cli.run(["desk", "update", "--root", str(tmp_path), "--apply"]) == 0

    # Ensure it's clean now
    assert cli.run(["desk", "update", "--root", str(tmp_path)]) == 0


def test_desk_update_untracks_a_document_whose_file_is_gone(tmp_path: Path) -> None:
    """A deleted file must be untracked, not re-indexed.

    `git rm` on a tracked document leaves the store describing something that is
    not there, and neither 'stores update' nor an index rebuild clears it.
    """
    from sldb.api.model_registry.model_reference import resolve_model_ref
    from sldb.store.diagnostics import diagnose_store

    from deskops.surfaces.cli.main import main

    assert main(["init", str(tmp_path)]) == 0
    assert (
        main(
            [
                "add",
                "atom",
                "--root",
                str(tmp_path),
                "--title",
                "Gone soon",
                "--five-wh-one-plus",
                "what",
                "--answer",
                "Answered.",
            ]
        )
        == 0
    )

    atom = tmp_path / "desk" / "atoms" / "atom-gone-soon.md"
    assert atom.exists()
    atom.unlink()

    assert main(["desk", "update", "--root", str(tmp_path)]) != 0
    assert main(["desk", "update", "--root", str(tmp_path), "--apply"]) == 0

    diagnosis = diagnose_store(tmp_path / ".sldb", resolve_model_ref, project_root=tmp_path, pythonpath=str(tmp_path))
    notes = [doc.note.value for model in diagnosis.models for doc in model.documents]
    assert "missing" not in notes


def test_desk_update_retires_the_renamed_lifecycle_edges_and_keeps_the_desks_own(lifecycle_desk: Path, capsys) -> None:
    """A desk seeded before `task_activates` was renamed to `task_hands_to_testing` still tracks the old
    RelationDoc and its RelationTypeDoc next to the new seeds; `advance` takes the old edge and fails
    asking for `desk update --apply` again (loop). One --apply must retire the old pair -- and leave a
    desk's own edge, which the package never declared, alone -- so advance takes the new edge."""
    from deskops.core.paths import package_pythonpath
    from deskops.operations import DeskopsOperations
    from deskops.surfaces.cli.main import main

    root = lifecycle_desk
    lifecycle_dir = root / "desk" / "lifecycle"
    old_type = lifecycle_dir / "type-task_activates.md"
    old_edge = lifecycle_dir / "execution-task_activates.md"
    old_type.write_text(
        (lifecycle_dir / "type-task_hands_to_testing.md")
        .read_text(encoding="utf-8")
        .replace("task_hands_to_testing", "task_activates"),
        encoding="utf-8",
    )
    old_edge.write_text(
        (lifecycle_dir / "execution-task_hands_to_testing.md")
        .read_text(encoding="utf-8")
        .replace("task_hands_to_testing", "task_activates"),
        encoding="utf-8",
    )
    track_document_file(
        root / ".sldb", "RelationTypeDoc", old_type, name="task_activates", pythonpath=package_pythonpath(), force=True
    )
    track_document_file(
        root / ".sldb",
        "RelationDoc",
        old_edge,
        name="execution-task_activates",
        pythonpath=package_pythonpath(),
        force=True,
    )
    own_edge = lifecycle_dir / "execution-own_gate.md"
    own_edge.write_text(
        "---\nsource_id: RitualDoc:ritual-execution\ntarget_id: RitualDoc:ritual-closeout\n"
        "relation_type: own_gate\ncondition: ''\nattributes:\n  sets:\n    status: draft\n"
        "  terminal: false\n---\n\n# Own gate\n",
        encoding="utf-8",
    )
    task_id = (
        DeskopsOperations(root)
        .create_task_bundle(
            {
                "title": "Renamed edge",
                "goal": "g",
                "scope": "s",
                "implementation_path": "i",
                "done_when": "d",
                "validation": ["pytest"],
                "task_type": "task.aggregate",
            }
        )
        .task_id
    )
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(root)]) == 1
    assert "execution-task_activates" in capsys.readouterr().out
    assert old_edge.is_file() and old_type.is_file(), "a dry run retires nothing"

    assert main(["desk", "update", "--root", str(root), "--apply"]) == 0
    capsys.readouterr()
    assert not old_edge.exists() and not old_type.exists()
    assert (lifecycle_dir / "execution-task_hands_to_testing.md").is_file()
    assert (lifecycle_dir / "type-task_hands_to_testing.md").is_file()
    assert own_edge.is_file(), "an edge the package never declared is the desk's own"

    assert main(["advance", "task", task_id, "--root", str(root)]) == 0
    advanced = capsys.readouterr().out
    assert "ritual-testing" in advanced and "task_hands_to_testing" in advanced
    task_text = (root / "desk" / "tasks" / f"{task_id}.md").read_text(encoding="utf-8")
    assert "task_hands_to_testing" in task_text and "task_activates" not in task_text

    assert main(["desk", "update", "--root", str(root)]) == 0
    assert "Desk is up to date." in capsys.readouterr().out


def test_write_lifecycle_graph_retires_the_renamed_edges_only_lifecycle_takes_too(lifecycle_desk: Path) -> None:
    """`desk update --apply --only lifecycle` goes through `write_lifecycle_graph`, not the full
    update above: it retires the renamed pair there too."""
    from deskops.core.lifecycle import write_lifecycle_graph

    root = lifecycle_desk
    lifecycle_dir = root / "desk" / "lifecycle"
    old_edge = lifecycle_dir / "execution-task_activates.md"
    old_edge.write_text(
        (lifecycle_dir / "execution-task_hands_to_testing.md")
        .read_text(encoding="utf-8")
        .replace("task_hands_to_testing", "task_activates"),
        encoding="utf-8",
    )
    from deskops.operations import DeskopsOperations

    changes = write_lifecycle_graph(root, seeder=DeskopsOperations(root))
    assert "retired desk/lifecycle/execution-task_activates.md (renamed to task_hands_to_testing)" in changes
    assert not old_edge.exists()


def test_desk_update_apply_on_a_fresh_repo_writes_the_lifecycle_graph(tmp_path: Path, capsys) -> None:
    """One --apply on a fresh repo must leave a desk that the next update calls up to date."""
    cli = CLI()

    assert cli.run(["desk", "update", "--root", str(tmp_path), "--apply"]) == 0
    capsys.readouterr()

    assert cli.run(["desk", "update", "--root", str(tmp_path)]) == 0
    assert "Desk is up to date." in capsys.readouterr().out


def _make_faq_model_legacy(root: Path) -> None:
    """Rewrite the store as it looked when the deskops FAQ model was still `FAQDoc`.

    The indexes live in `.sldb/core/index.sqlite` now (the YAML files under `.sldb/core/` are
    gone), so the rewrite goes through sldb's own load/save of each index record instead of
    renaming files: store entry, model node and document rows move to the old `FAQDoc` name.
    """
    from sldb.store.io import (
        load_documents_index,
        load_models_index,
        load_store_index,
        save_documents_index,
        save_models_index,
        save_store_index,
    )

    store = root / ".sldb"
    index = load_store_index(store)
    entry = next(model for model in index.models if model.name == "DeskFAQDoc")
    model_index = load_models_index(root / entry.models_index)
    documents_index = load_documents_index(root / model_index.documents_index)
    entry.name = "FAQDoc"
    entry.model_ref = "deskops.models:FAQDoc"
    entry.models_index = ".sldb/core/models/FAQDoc.yaml"
    save_store_index(store, index)

    legacy_model_index = model_index.model_copy(
        update={
            "name": "FAQDoc",
            "model_ref": "deskops.models:FAQDoc",
            "documents_index": ".sldb/core/documents/FAQDoc.yaml",
            "sections_index": ".sldb/runtime/sections/FAQDoc.yaml",
        }
    )
    save_models_index(root / ".sldb" / "core" / "models" / "FAQDoc.yaml", legacy_model_index)
    save_documents_index(root / legacy_model_index.documents_index, documents_index)


def test_desk_update_apply_migrates_the_legacy_faq_model(tmp_path: Path, capsys) -> None:
    from sldb.api import describe_model

    from deskops.surfaces.cli.main import main

    assert main(["init", str(tmp_path)]) == 0
    assert (
        main(
            [
                "add",
                "faq-doc",
                "--root",
                str(tmp_path),
                "--title",
                "Legacy FAQ",
                "--body",
                "Question?\n\nAnswer.",
            ]
        )
        == 0
    )
    faq_path = tmp_path / "desk" / "faq" / "faq-legacy-faq.md"
    original = faq_path.read_bytes()
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(tmp_path), "--apply"]) == 0
    capsys.readouterr()
    _make_faq_model_legacy(tmp_path)

    assert main(["desk", "update", "--root", str(tmp_path)]) == 1
    assert "Legacy FAQ model" in capsys.readouterr().out

    assert main(["desk", "update", "--root", str(tmp_path), "--apply"]) == 0
    capsys.readouterr()

    from sldb.store.io import load_store_index

    names = {model.name for model in load_store_index(tmp_path / ".sldb").models}
    assert "DeskFAQDoc" in names
    assert "FAQDoc" not in names

    documents = describe_model(
        tmp_path / ".sldb",
        "DeskFAQDoc",
        pythonpath=str(Path(__file__).resolve().parents[1]),
    ).documents
    assert [document.name for document in documents] == ["faq-legacy-faq"]
    assert faq_path.read_bytes() == original

    assert main(["desk", "update", "--root", str(tmp_path)]) == 0


def test_desk_update_does_not_call_the_owner_store_models_copies(tmp_path: Path, monkeypatch, capsys) -> None:
    from deskops.ops.bootstrap import SLDBBootstrap
    from deskops.surfaces.cli.main import main

    # Without an owner store, init registers the models directly, which is the
    # shape of the deskops owner store itself.
    monkeypatch.setattr(SLDBBootstrap, "_deskops_owner_store", lambda self: None)
    assert main(["init", str(tmp_path)]) == 0
    assert main(["desk", "update", "--root", str(tmp_path), "--apply"]) == 0
    other = tmp_path.parent / f"{tmp_path.name}-owner" / ".sldb"
    other.mkdir(parents=True)
    capsys.readouterr()

    monkeypatch.setattr(SLDBBootstrap, "_deskops_owner_store", lambda self: other)
    main(["desk", "update", "--root", str(tmp_path)])
    assert "Copied deskops models" in capsys.readouterr().out, "another store's direct models are copies"

    owner = tmp_path / ".sldb"
    monkeypatch.setattr(SLDBBootstrap, "_deskops_owner_store", lambda self: owner)
    main(["desk", "update", "--root", str(tmp_path)])
    assert "Copied deskops models" not in capsys.readouterr().out


def test_desk_update_apply_resigns_a_moved_model_contract(tmp_path: Path, capsys) -> None:
    from sldb.store.hashing import hash_model_contract
    from sldb.store.io import load_models_index, load_store_index, save_models_index

    from deskops.core.models import RitualDoc
    from deskops.surfaces.cli.main import main

    assert main(["init", str(tmp_path)]) == 0
    # The model node lives in the SQLite index (`.sldb/core/index.sqlite`), not in a YAML
    # file: corrupt its contract through sldb's load/save of the record.
    entry = next(model for model in load_store_index(tmp_path / ".sldb").models if model.name == "RitualDoc")
    model_path = tmp_path / entry.models_index
    model_index = load_models_index(model_path)
    model_index.contract_hash = "0" * 64
    save_models_index(model_path, model_index)
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(tmp_path)]) == 1
    assert "Moved model contracts: RitualDoc" in capsys.readouterr().out

    assert main(["desk", "update", "--root", str(tmp_path), "--apply"]) == 0
    capsys.readouterr()

    resigned = load_models_index(model_path)
    assert resigned.contract_hash == hash_model_contract(RitualDoc)
    assert main(["desk", "update", "--root", str(tmp_path)]) == 0


def test_declared_includes_treat_extra_boards_in_tasks_as_boards(tmp_path: Path) -> None:
    """`deskops add board` writes `board-<slug>.md` next to Board.md (ARTIFACT_PATHS puts boards in
    tasks/); tracking it as a TaskDoc fails validation (no `status`) and breaks `desk update --apply`.
    The declared includes (deskops/data/desk_declaration.yaml) name it a BoardDoc and track the seeded
    Board by its path (CC35b d1). A bare `task-*.md` with no `add task` behind it is pending as a
    TaskDoc: `desk update` tracks the TaskDocs that appear in desk/tasks/ (under the model their
    `task_type` selects; none here, so the generic model)."""
    from deskops.ops.desk_seed import pending_desk_includes

    seed_desk(tmp_path)
    tasks = tmp_path / "desk" / "tasks"
    (tasks / "board-compromisos-26-10.md").write_text("# Board\n", encoding="utf-8")
    (tasks / "task-doc-7.md").write_text("# Task\n", encoding="utf-8")

    pending = pending_desk_includes(tmp_path)
    assert ("BoardDoc", "desk/tasks/board-compromisos-26-10.md") in pending
    assert ("TaskDoc", "desk/tasks/task-doc-7.md") in pending
    # Without a store, the lifecycle graph (CC31), the activation rules (CC32) and the seeded
    # Board (CC35b d1) the scaffold wrote are pending too.
    assert [row for row in pending if row[0] not in ("RelationTypeDoc", "RelationDoc", "RitualDoc", "RuleDoc")] == [
        ("BoardDoc", "desk/tasks/Board.md"),
        ("BoardDoc", "desk/tasks/board-compromisos-26-10.md"),
        ("TaskDoc", "desk/tasks/task-doc-7.md"),
    ]


def test_declared_includes_cover_what_desk_update_used_to_guess(tmp_path: Path) -> None:
    """One `{model, glob}` per desk folder `desk update --apply` tracked by path, under the model's
    own id pattern; the scaffold's own files (pills.md) match no glob. The lifecycle graph is tracked
    by its declared paths (CC31): the RelationDocs by name, the lifecycle rituals by their ids; the
    activation rules (CC32) and the closeout rules (CC33b) by their globs, the seeded Board and phase ritual by
    theirs (CC35b d1)."""
    from deskops.ops.desk_seed import desk_declaration

    include = desk_declaration("x").include
    rules: dict[str, list[str]] = {}
    for rule in include:
        if "glob" in rule:
            rules.setdefault(rule["model"], []).append(rule["glob"])
    listed = {rule["model"]: rule["paths"] for rule in include if "paths" in rule}
    assert listed == {
        "RelationDoc": [
            "desk/lifecycle/execution-task_hands_to_testing.md",
            "desk/lifecycle/testing-task_hands_to_closeout.md",
            "desk/lifecycle/testing-task_returns_to_execution.md",
            "desk/lifecycle/closeout-task_completes.md",
            "desk/lifecycle/execution-superseded.md",
            "desk/lifecycle/execution-resolved-by.md",
            "desk/lifecycle/execution-legacy-resolved.md",
            "desk/lifecycle/testing-superseded.md",
            "desk/lifecycle/testing-resolved-by.md",
            "desk/lifecycle/testing-legacy-resolved.md",
            "desk/lifecycle/closeout-superseded.md",
            "desk/lifecycle/closeout-resolved-by.md",
            "desk/lifecycle/closeout-legacy-resolved.md",
        ],
        "BoardDoc": ["desk/tasks/Board.md"],
        "RitualDoc": [
            {"path": "desk/rituals/phase.md", "name": "ritual-phase"},
            {"path": "desk/rituals/execution.md", "name": "ritual-execution"},
            {"path": "desk/rituals/testing.md", "name": "ritual-testing"},
            {"path": "desk/rituals/closeout.md", "name": "ritual-closeout"},
        ],
    }
    assert rules == {
        "InboxNoteDoc": ["desk/inbox/*.md"],
        "TaskDoc": ["desk/drawer/tasks/task-*.md"],
        "RelationTypeDoc": ["desk/lifecycle/type-*.md"],
        "RuleDoc": [
            "desk/lifecycle/rule-activation-*.md",
            "desk/lifecycle/rule-closeout-*.md",
            "desk/lifecycle/rule-adr-*.md",
        ],
        "BoardDoc": ["desk/tasks/board-*.md"],
        "PillDoc": ["desk/contexts/pill-*.md"],
        "RitualDoc": ["desk/rituals/ritual-*.md"],
        "AtomDoc": ["desk/atoms/atom-*.md"],
        "ProtoAtomDoc": ["desk/atoms/proto-*.md"],
        "RoleDoc": ["desk/roles/*.md"],
        "RepositoryDoc": ["desk/registry/*.md"],
        "StepDoc": ["desk/steps/*.md"],
        "DeskFAQDoc": ["desk/faq/*.md"],
    }


def test_desk_update_apply_keeps_the_local_path_of_a_declared_model(tmp_path: Path, monkeypatch, capsys) -> None:
    """A store that declares a deskops model with a local source path keeps that path."""
    from deskops.surfaces.cli.main import main

    monkeypatch.setattr(SLDBBootstrap, "_deskops_owner_store", lambda self: None)
    assert main(["init", str(tmp_path)]) == 0
    source = tmp_path / "deskops" / "models" / "role.py"
    source.parent.mkdir(parents=True)
    source.write_text("# local model source\n", encoding="utf-8")
    store_yaml = tmp_path / ".sldb" / "store.yaml"
    store = yaml.safe_load(store_yaml.read_text(encoding="utf-8"))
    for entry in store["models"]:
        if entry["name"] == "RoleDoc":
            entry["path"] = "deskops/models/role.py"
    store_yaml.write_text(yaml.safe_dump(store, sort_keys=False), encoding="utf-8")
    # The store index and the model node live in `.sldb/core/index.sqlite` now, not in YAML
    # files under `.sldb/core/`: set the local path through sldb's load/save of each record
    # (`.sldb/store.yaml`, the declaration, is still a file, handled above).
    from sldb.store.io import load_models_index, load_store_index, save_models_index, save_store_index

    store_index = load_store_index(tmp_path / ".sldb")
    for entry in store_index.models:
        if entry.name == "RoleDoc":
            entry.path = "deskops/models/role.py"
    save_store_index(tmp_path / ".sldb", store_index)
    model_path = tmp_path / ".sldb" / "core" / "models" / "RoleDoc.yaml"
    index = load_models_index(model_path)
    index.path = "deskops/models/role.py"
    save_models_index(model_path, index)

    # Another deskops checkout owns the models; this store only declares local copies.
    owner_root = tmp_path.parent / f"{tmp_path.name}-owner"
    owner_root.mkdir()
    monkeypatch.setattr(SLDBBootstrap, "_deskops_owner_store", lambda self: None)
    assert main(["init", str(owner_root)]) == 0
    owner = owner_root / ".sldb"
    monkeypatch.setattr(SLDBBootstrap, "_deskops_owner_store", lambda self: owner)
    capsys.readouterr()

    main(["desk", "update", "--root", str(tmp_path), "--apply"])
    capsys.readouterr()

    after = load_models_index(model_path)
    assert after.path == "deskops/models/role.py"
    store_after = yaml.safe_load(store_yaml.read_text(encoding="utf-8"))
    role = next(entry for entry in store_after["models"] if entry["name"] == "RoleDoc")
    assert role.get("path") == "deskops/models/role.py"
    assert not role.get("origin")
