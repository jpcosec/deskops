"""Contrato de la extensión MCP de deskops: cada operación listada es una herramienta.

Sin el arreglo, `register` solo publicaba las dos herramientas de sonda
(`deskops_probe_ping`, `deskops_probe_models`): ninguna operación del desk
(show, list, next, advance, closeout, review, dispatch prompt, message, doctor)
era alcanzable por MCP. La extensión delega en `DeskopsOperations` (message y
doctor reutilizan su handler CLI único), así que acá se prueba el contrato de
la superficie — nombres publicados, nivel de escritura y delegación — con la
fachada sustituida por un doble que devuelve valores conocidos.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

import deskops.surfaces.mcp_extension as mcp_extension

EXPECTED_TOOLS = {
    "deskops_probe_ping",
    "deskops_probe_models",
    "deskops_show_task",
    "deskops_list_tasks",
    "deskops_next",
    "deskops_advance",
    "deskops_closeout_verify",
    "deskops_closeout_commit",
    "deskops_review_status",
    "deskops_review_dispose",
    "deskops_review_record",
    "deskops_dispatch_prompt",
    "deskops_message_list",
    "deskops_message_read",
    "deskops_message_send",
    "deskops_doctor",
}

WRITE_TOOLS = [
    "deskops_advance",
    "deskops_closeout_commit",
    "deskops_review_dispose",
    "deskops_review_record",
    "deskops_message_send",
]


@dataclass
class FakeTask:
    id: str = "task-x"
    status: str = "draft"
    host: str | None = None
    owner: str | None = None


class FakeServer:
    def __init__(self) -> None:
        self.tools: dict[str, Any] = {}

    def tool(self):
        def decorator(fn):
            self.tools[fn.__name__] = fn
            return fn

        return decorator


class FakeContext:
    def __init__(self, project_root: Path, level: int = 0) -> None:
        self.project_root = project_root
        self.store_path = project_root / ".sldb"
        self.level = level
        self.actor = "agent:test"


class FakeOperations:
    """El doble de `DeskopsOperations` que la extensión construye por llamada."""

    instances: list[FakeOperations] = []

    def __init__(self, root: Path) -> None:
        self.root = root
        FakeOperations.instances.append(self)

    def show_task(self, task_id: str):
        return (FakeTask(id=task_id), [{"relation_type": "r", "holds": True}])

    def list_tasks(self, host: str | None = None, tags: list[str] | None = None):
        return [FakeTask(host=host)]

    def next_action_report(self, task_selector=None, host=None, tags=None):
        return {"kind": "task", "task": {"id": task_selector or "task-x"}, "host": host, "tags": tags}

    def advance_task(self, task_id: str, back_reason: str | None = None):
        return (FakeTask(id=task_id), {"message": "advanced", "blocked": False})

    def verify_task_closeout(self, task_selector: str, run_dir=None, **kwargs):
        return {
            "ok": True,
            "task": task_selector,
            "run_dir": run_dir,
            "write_receipts": kwargs.get("write_receipts", False),
        }

    def closeout_commit(self, task_id: str, **kwargs):
        return {
            "exit_code": 0,
            "messages": [f"closed {task_id}"],
            "kwargs": {k: v for k, v in kwargs.items() if v is not None},
        }

    def review_status(self, target=None):
        return [{"key": target or "task-x", "state": "pending"}]

    def review_dispose(self, review_id: str, verdict: str, reason: str):
        return {"review_id": review_id, "verdict": verdict, "reason": reason}

    def review_record(self, task_id: str, kind: str, evidence=None, reason: str = "", operator=None):
        return {"task_id": task_id, "kind": kind, "reason": reason}

    def task_prompt(self, role: str, task_id: str, runtime: str = "scion", **kwargs):
        return f"prompt[{runtime}] {role}@{task_id}"


def register_tools(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, level: int = 0) -> FakeServer:
    FakeOperations.instances = []
    monkeypatch.setattr(mcp_extension, "DeskopsOperations", FakeOperations)
    server = FakeServer()
    mcp_extension.register(server, FakeContext(tmp_path, level=level))
    return server


def test_register_publishes_every_listed_operation(tmp_path, monkeypatch) -> None:
    server = register_tools(tmp_path, monkeypatch)
    assert EXPECTED_TOOLS <= set(server.tools)


@pytest.mark.parametrize("name", WRITE_TOOLS)
def test_write_tools_refuse_below_level_1_without_running(tmp_path, monkeypatch, name) -> None:
    server = register_tools(tmp_path, monkeypatch, level=0)
    args = {
        "deskops_advance": {"task_id": "task-x"},
        "deskops_closeout_commit": {"task_id": "task-x", "run_dir": "runs/subagents/r"},
        "deskops_review_dispose": {"review_id": "rev-1", "verdict": "accepted", "reason": "ok"},
        "deskops_review_record": {"task_id": "task-x", "kind": "owner", "reason": "ok"},
        "deskops_message_send": {"kind": "note", "body": "hola"},
    }[name]
    answer = server.tools[name](**args)
    assert answer["found"] is False
    assert answer["signal"] == {"class": "unknown_tool", "name": name}
    assert "level 1" in answer["explanation"]
    assert FakeOperations.instances == []  # nada corrió: ni siquiera se construyó la fachada


def test_read_tools_delegate_to_operations(tmp_path, monkeypatch) -> None:
    server = register_tools(tmp_path, monkeypatch)
    shown = server.tools["deskops_show_task"]("task-x")
    assert shown["found"] is True and shown["task"]["id"] == "task-x"
    assert shown["lifecycle_gates"] == [{"relation_type": "r", "holds": True}]

    listed = server.tools["deskops_list_tasks"]()
    assert listed["tasks"] == [{"id": "task-x", "status": "draft", "host": None, "owner": None}]

    listed = server.tools["deskops_list_tasks"](tags=["owner:jp"])
    assert listed["tasks"][0]["owner"] is None

    nxt = server.tools["deskops_next"]("task-x", host="scion", tags=["owner:jp"])
    assert nxt["task"]["id"] == "task-x" and nxt["host"] == "scion" and nxt["tags"] == ["owner:jp"]

    verified = server.tools["deskops_closeout_verify"]("task-x", run_dir="runs/x")
    assert verified == {"ok": True, "task": "task-x", "run_dir": "runs/x", "write_receipts": False}

    status = server.tools["deskops_review_status"]("task-x")
    assert status == {"reviews": [{"key": "task-x", "state": "pending"}]}

    prompt = server.tools["deskops_dispatch_prompt"]("executor", "task-x")
    assert prompt == {"role": "executor", "task_id": "task-x", "prompt": "prompt[scion] executor@task-x"}


def test_write_tools_delegate_to_operations_at_level_1(tmp_path, monkeypatch) -> None:
    server = register_tools(tmp_path, monkeypatch, level=1)

    advanced = server.tools["deskops_advance"]("task-x")
    assert advanced["found"] is True and advanced["task"]["id"] == "task-x"
    assert advanced["result"] == {"message": "advanced", "blocked": False}

    committed = server.tools["deskops_closeout_commit"]("task-x", reason="manual")
    assert committed["exit_code"] == 0 and committed["kwargs"] == {"reason": "manual"}

    disposed = server.tools["deskops_review_dispose"]("rev-1", "accepted", "ok")
    assert disposed == {"review_id": "rev-1", "verdict": "accepted", "reason": "ok"}

    recorded = server.tools["deskops_review_record"]("task-x", "owner", reason="ok")
    assert recorded == {"task_id": "task-x", "kind": "owner", "reason": "ok"}


def test_message_list_and_read_use_the_existing_handler(tmp_path, monkeypatch) -> None:
    inbox = tmp_path / "desk" / "inbox"
    inbox.mkdir(parents=True)
    (inbox / "20260101-note-hola.md").write_text("# Hola\n\ncuerpo\n", encoding="utf-8")
    server = register_tools(tmp_path, monkeypatch)

    listed = server.tools["deskops_message_list"]()
    assert [note["id"] for note in listed["notes"]] == ["20260101-note-hola"]
    assert listed["notes"][0]["title"] == "Hola"

    read = server.tools["deskops_message_read"]("hola")
    assert read["found"] is True and read["title"] == "Hola" and "cuerpo" in read["body"]

    missing = server.tools["deskops_message_read"]("no-existe")
    assert missing["found"] is False and missing["signal"]["class"] == "unknown_document"
