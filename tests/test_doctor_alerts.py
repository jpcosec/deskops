"""`deskops doctor` keeps what breaks the desk apart from what only moved.

An error is damage and fails the command. An alert is the store having moved under an expected
change (a document edited, moved or added by hand, a contract that changed): it is always
printed, with the command that registers it, and alone it exits 0. `--repair` acts on errors
only. See `deskops.doctor_findings`.
"""

from __future__ import annotations

from pathlib import Path

from test_doctor_unmodeled_surfaces import _init_repo, _prepare_current_modeled_surfaces, _write

from deskops.core.paths import package_pythonpath
from deskops.surfaces.cli.main import main


def _store_check_says(monkeypatch, documents: list[dict], **store: object) -> None:
    # A model deskops does not own, so the placeholder Markdown is not read as a TaskDoc.
    payload = {"models": [{"name": "NoteDoc", "documents": documents}], **store}

    monkeypatch.setattr("sldb.api.check_store", lambda *a, **k: payload)


def _desk(tmp_path: Path, capsys) -> tuple[Path, list[dict]]:
    root = tmp_path / "project"
    _init_repo(root, capsys)
    return root, [{"path": p, "note": "ok"} for p in _prepare_current_modeled_surfaces(root)]


def _doctor(root: Path, capsys, *extra: str) -> tuple[int, str]:
    code = main(["doctor", "--root", str(root), *extra])
    return code, capsys.readouterr().out


def test_hitl_with_only_a_note_for_the_human_does_not_alert(tmp_path: Path, monkeypatch, capsys) -> None:
    root, docs = _desk(tmp_path, capsys)
    _write(root / "desk" / "hitl" / "nota-para-el-humano.md")
    _store_check_says(monkeypatch, docs)
    code, out = _doctor(root, capsys)
    assert code == 0
    assert "desk/hitl/" not in out


def test_hitl_with_agent_files_alerts(tmp_path: Path, monkeypatch, capsys) -> None:
    root, docs = _desk(tmp_path, capsys)
    _write(root / "desk" / "hitl" / "nota-para-el-humano.md")
    _write(root / "desk" / "hitl" / "agent-report.json", "{}")
    _write(root / "desk" / "hitl" / "ui-8-impl" / "brief.md")
    _store_check_says(monkeypatch, docs)
    code, out = _doctor(root, capsys)
    assert code == 0
    assert "desk/hitl/agent-report.json is not for the human" in out
    assert "desk/hitl/ui-8-impl is not for the human" in out
    assert "desk/hitl/nota-para-el-humano.md" not in out
    assert "Errors" not in out


def test_an_edited_document_is_an_alert_and_the_desk_stays_healthy(tmp_path: Path, monkeypatch, capsys) -> None:
    root, docs = _desk(tmp_path, capsys)
    _write(root / "desk" / "tasks" / "task-a.md")
    _store_check_says(monkeypatch, [*docs, {"path": "desk/tasks/task-a.md", "note": "data_mutation"}])
    code, out = _doctor(root, capsys)
    assert code == 0
    assert "Edited: desk/tasks/task-a.md (edited since the store indexed it)" in out
    assert "register edits, moves and new documents with: deskops desk update --apply" in out
    assert "Errors" not in out
    assert "Desk is healthy, with 1 alert(s)." in out


def test_a_document_moved_by_hand_is_one_move_alert_not_a_broken_desk(tmp_path: Path, monkeypatch, capsys) -> None:
    root, docs = _desk(tmp_path, capsys)
    _write(root / "desk" / "tasks" / "task-a.md")
    _store_check_says(monkeypatch, [*docs, {"path": "desk/tasks/old/task-a.md", "note": "missing"}])
    code, out = _doctor(root, capsys)
    assert code == 0
    assert "Moved: desk/tasks/old/task-a.md -> desk/tasks/task-a.md" in out
    assert "Not tracked yet" not in out and "gone" not in out


def test_a_tracked_document_that_is_gone_is_an_error(tmp_path: Path, monkeypatch, capsys) -> None:
    root, docs = _desk(tmp_path, capsys)
    _store_check_says(monkeypatch, [*docs, {"path": "desk/tasks/task-a.md", "note": "missing"}])
    code, out = _doctor(root, capsys)
    assert code == 1
    assert "Errors (the desk is broken):" in out
    assert "Tracked document is gone: desk/tasks/task-a.md" in out


def test_repair_leaves_alerts_to_desk_update(tmp_path: Path, monkeypatch, capsys) -> None:
    root, docs = _desk(tmp_path, capsys)
    _write(root / "desk" / "tasks" / "task-a.md")
    _store_check_says(monkeypatch, [*docs, {"path": "desk/tasks/task-a.md", "note": "data_mutation"}])
    code, out = _doctor(root, capsys, "--repair")
    assert code == 0
    assert "Repairs applied" not in out
    assert "Edited: desk/tasks/task-a.md" in out


def test_a_model_contract_change_is_one_alert_not_an_edit_per_document(tmp_path: Path, monkeypatch, capsys) -> None:
    """Every document of a model whose contract changed carries `contract_mutation`: doctor
    reports the model once, not `Edited:` for each document, and stays healthy (alert)."""
    root, docs = _desk(tmp_path, capsys)
    for name in ("task-a", "task-b", "task-c"):
        _write(root / "desk" / "tasks" / f"{name}.md")
    changed = [
        {"path": f"desk/tasks/{name}.md", "note": "contract_mutation"} for name in ("task-a", "task-b", "task-c")
    ]
    models = [{"name": "NoteDoc", "documents": docs}, {"name": "TaskDoc", "documents": changed}]
    payload = {"models": models, "moved_contracts": ["TaskDoc"], "alerts": []}
    monkeypatch.setattr("sldb.api.check_store", lambda *a, **k: payload)
    code, out = _doctor(root, capsys)
    assert code == 0
    assert out.count("model contract changed: TaskDoc") == 1
    assert "Edited:" not in out
    assert "contract changed since it was indexed" not in out

    # Without the summary's `moved_contracts` (older sldb), the per-document notes still
    # yield the same single per-model alert.
    payload = {"models": models}
    monkeypatch.setattr("sldb.api.check_store", lambda *a, **k: payload)
    code, out = _doctor(root, capsys)
    assert code == 0
    assert out.count("model contract changed: TaskDoc") == 1
    assert "Edited:" not in out


def test_doctor_passes_the_package_pythonpath_to_the_store_check(tmp_path: Path, monkeypatch, capsys) -> None:
    """The model classes import from the running deskops package, not from the caller's cwd:
    every `check_store` doctor makes (its inspection and its own) names that pythonpath."""
    root, docs = _desk(tmp_path, capsys)
    seen: list[dict] = []

    def spy(*args, **kwargs):
        seen.append(kwargs)
        return {"models": [{"name": "NoteDoc", "documents": docs}]}

    monkeypatch.setattr("sldb.api.check_store", spy)
    code, out = _doctor(root, capsys)
    assert code == 0
    assert seen, "doctor never consulted the store"
    assert all(call.get("pythonpath") == package_pythonpath() for call in seen)


def test_store_level_moves_are_alerts_in_old_and_new_sldb_output(tmp_path: Path, monkeypatch, capsys) -> None:
    root, docs = _desk(tmp_path, capsys)
    _store_check_says(monkeypatch, docs, moved_contracts=["TaskDoc"], roster_only=["PillDoc"])
    code, out = _doctor(root, capsys)
    assert code == 0
    assert "model contract changed: TaskDoc" in out
    assert "document list of PillDoc not reindexed" in out

    alerts = [
        {
            "code": "store/roster-stale",
            "subject": "PillDoc",
            "what": "roster not reindexed",
            "fix": "sldb stores update",
        },
        # Already reported from the document's own note: not repeated.
        {
            "code": "store/data-mutation",
            "subject": "TaskDoc:task-a",
            "what": "fields changed",
            "fix": "",
            "document": "task-a",
        },
    ]
    errors = [{"code": "store/unimportable_model", "subject": "StepDoc", "what": "model does not import", "fix": ""}]
    _store_check_says(monkeypatch, docs, alerts=alerts, errors=errors)
    code, out = _doctor(root, capsys)
    assert code == 1
    assert "PillDoc: roster not reindexed" in out.split("Alerts")[1]
    assert "StepDoc: model does not import" in out.split("Alerts")[0]
    assert "fields changed" not in out
