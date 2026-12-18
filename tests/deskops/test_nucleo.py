"""deskops core: an initialized desk is a valid sldb store and its gates are data.

These tests import only ``deskops`` (never the old package) and isolate ``HOME`` so the
sldb global catalog never touches the real ``~/.sldb``.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sldb.api import check_store, registered_models, tag_namespaces, take_transition

from deskops import MODEL_REFS, create, init_desk, read, resolve, update_field

TASK = {
    "id": "task-probar-el-flujo",
    "title": "Probar el flujo",
    "goal": "Un desk inicializado pasa el chequeo del store.",
    "scope": "Solo el núcleo de deskops.",
    "implementation_path": "create() sobre sldb.api en una transacción.",
    "done_when": "La tarea nace en ritual-execution con status draft.",
    "task_type": "task.docs",
    "validation": ["pytest -q tests/deskops"],
}


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    return init_desk(root)


def test_initialized_desk_passes_store_check(desk: Path) -> None:
    result = check_store(desk / ".sldb", desk, pythonpath=str(desk))
    assert result["ok"] is True, result["errors"]
    assert result["errors"] == []

    registered = {model.name for model in registered_models(desk / ".sldb")}
    assert set(MODEL_REFS) <= registered
    assert len(MODEL_REFS) == 22  # sin los 7 tipos de tarea (modelos declarados, C4b); con PRDoc y ArtifactDoc

    assert {item["name"] for item in tag_namespaces(desk / ".sldb")} == {
        "artifact",
        "domain",
        "host",
        "layer",
        "owner",
        "source",
        "system",
        "topic",
        "workspace",
    }
    assert (desk / "desk/config.json").is_file()
    assert (desk / "desk/tasks/Board.md").is_file()
    assert (desk / "desk/runtimes/runtime-pi-deepseek-flash.md").is_file()
    assert len(list((desk / "desk/rituals").glob("*.md"))) == 4
    assert len(list((desk / "desk/lifecycle").glob("rule-*.md"))) == 19


def test_create_task_docs_starts_at_execution_draft(desk: Path) -> None:
    row = create(desk, "TaskDocsDoc", TASK)
    assert row["path"] == "desk/tasks/task-probar-el-flujo.md"

    doc = read(desk, "task-probar-el-flujo")
    assert doc["status"] == "draft"
    assert doc["current_node"] == "ritual-execution"
    assert doc["history"] == []
    assert doc["task_type"] == "task.docs"

    assert resolve(desk, "TaskDocsDoc:task-probar-el-flujo") == row
    assert resolve(desk, "task-probar-") == row  # unique prefix


def test_advance_without_preflight_is_blocked_by_the_rule(desk: Path) -> None:
    create(desk, "TaskDocsDoc", TASK)
    taken = take_transition(desk / ".sldb", "TaskDocsDoc:task-probar-el-flujo", pythonpath=str(desk))
    assert taken.taken is False
    messages = " ".join(finding["what"] for finding in taken.findings)
    assert "recibo preflight aceptado, intacto y producido por un motor" in messages
    assert read(desk, "task-probar-el-flujo")["status"] == "draft"


def test_inconsistent_lifecycle_write_is_rejected(desk: Path) -> None:
    create(desk, "TaskDocsDoc", TASK)
    with pytest.raises(Exception, match="lifecycle is inconsistent"):
        update_field(desk, "task-probar-el-flujo", "status", "active")
    assert read(desk, "task-probar-el-flujo")["status"] == "draft"


def test_undeclared_tag_namespace_is_rejected(desk: Path) -> None:
    with pytest.raises(Exception, match="bogusns"):
        create(desk, "TaskDocsDoc", {**TASK, "id": "task-tag-malo", "tags": ["bogusns:x"]})
    with pytest.raises(LookupError):
        resolve(desk, "task-tag-malo")


def test_closeout_evidence_vocabulary_is_closed(desk: Path) -> None:
    with pytest.raises(Exception, match="closed vocabulary"):
        create(
            desk,
            "TaskDocsDoc",
            {**TASK, "id": "task-vocab", "closeout_evidence": ["inventada"]},
        )
