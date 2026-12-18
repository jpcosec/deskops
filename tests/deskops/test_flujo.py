"""view_flow: the lifecycle documents of a desk drawn as BPMN by specIR, with the open tasks per ritual."""

from __future__ import annotations

import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from deskops import create, init_desk
from deskops.operations import interface

TASK = {
    "id": "task-en-flujo",
    "title": "En flujo",
    "goal": "Una tarea abierta en el ciclo.",
    "scope": "Solo el núcleo de deskops.",
    "implementation_path": "create() sobre sldb.api en una transacción.",
    "done_when": "La tarea nace en ritual-execution con status draft.",
    "task_type": "task.docs",
    "validation": ["pytest -q tests/deskops"],
}


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    create(root, "TaskDocsDoc", TASK)
    return str(root)


def test_view_flow_is_a_bpmn_of_the_lifecycle(desk: str) -> None:
    flow = interface.view_flow(root=desk)
    assert flow["format"] == "bpmn"
    tree = ET.fromstring(flow["bpmn"].split("?>", 1)[1])
    ns = {"b": "http://www.omg.org/spec/BPMN/20100524/MODEL", "d": "http://www.omg.org/spec/BPMN/20100524/DI"}
    ids = {el.get("id") for el in tree.iter() if el.get("id")}
    assert set(flow["elements"]) == {"ritual-execution", "ritual-testing", "ritual-closeout"}
    assert set(flow["elements"].values()) <= ids
    names = {flow_el.get("name") for flow_el in tree.iterfind(".//b:sequenceFlow", ns)}
    assert {"task_hands_to_testing", "task_completes [status = \"ready_for_closeout\"]"} <= names
    assert tree.find(".//{http://www.omg.org/spec/BPMN/20100524/DI}BPMNShape") is not None
    assert {"Task_ritual-execution", "Task_ritual-testing", "Task_ritual-closeout"} <= ids
    assert "StartEvent_ritual-execution" in ids  # the cycle starts at the entry ritual
    assert {"Task_cerrada", "Task_fuera"} <= ids


def test_view_flow_places_open_tasks_on_their_ritual(desk: str) -> None:
    flow = interface.view_flow(root=desk)
    assert [t["id"] for t in flow["tasks"].get("ritual-execution", [])] == ["task-en-flujo"]


def test_the_task_views_revision_is_the_version_advance_accepts(desk: str) -> None:
    from deskops.documents import update_field
    from deskops.operations.interface import OperationError, StaleVersion

    revision = interface.view("task", "task-en-flujo", root=desk)["revision"]
    try:
        interface.advance_task("task-en-flujo", version=revision, root=desk)
    except StaleVersion as exc:  # pragma: no cover - the bug this guards against
        pytest.fail(f"a revision read just now is stale: {exc}")
    except OperationError:
        pass  # the activation gate may refuse; what matters is that the guard let it through

    update_field(desk, "task-en-flujo", "goal", "Otro objetivo.")
    with pytest.raises(StaleVersion):
        interface.advance_task("task-en-flujo", version=revision, root=desk)


def test_a_task_that_does_not_exist_is_an_operation_error(desk: str) -> None:
    from deskops.operations.interface import OperationError

    with pytest.raises(OperationError):
        interface.view("task", "task-que-no-existe", root=desk)
    with pytest.raises(OperationError):
        interface.advance_task("task-que-no-existe", root=desk)


def test_a_registered_model_that_does_not_import_is_reported_not_hidden(
    desk: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from deskops import documents

    def broken(*_args, **_kwargs):
        raise ImportError("No module named 'deskops.models.viejo'")

    monkeypatch.setattr(documents, "load_registered_model", broken)
    with pytest.raises(RuntimeError, match="derived index is stale"):
        documents.task_models(desk)
    assert documents.model_type(desk, "NoSuchModelDoc") is None


def test_a_broken_model_that_is_not_a_task_is_skipped_with_a_warning(
    desk: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from deskops import documents

    real = documents.load_registered_model

    def broken_for_rules(store, name, *args, **kwargs):
        if name == "RuleDoc":
            raise ImportError("No module named 'pron.models'")
        return real(store, name, *args, **kwargs)

    monkeypatch.setattr(documents, "load_registered_model", broken_for_rules)
    with pytest.warns(UserWarning, match="RuleDoc"):
        kinds = documents.task_models(desk)
    assert "task.docs" in kinds
