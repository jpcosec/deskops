"""deskops2 HTTP surface: the operations interface served as GET reads and POST writes.

The server is generated like the CLI and the MCP (``deskops2/surfaces/http.py``); here it runs
on a free port over a throwaway desk and every answer is compared with the operation's own.
"""

from __future__ import annotations

import json
import subprocess
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from deskops2 import create, init_desk
from deskops2.operations import interface
from deskops2.surfaces.cli import jsonable
from deskops2.surfaces.http import make_server

TASK = {
    "id": "task-probar-el-flujo",
    "title": "Probar el flujo",
    "goal": "Un desk inicializado pasa el chequeo del store.",
    "scope": "Solo el núcleo de deskops2.",
    "implementation_path": "create() sobre sldb.api en una transacción.",
    "done_when": "La tarea nace en ritual-execution con status draft.",
    "task_type": "task.docs",
    "validation": ["pytest -q tests/deskops2"],
}


@pytest.fixture()
def served(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[str, Path]]:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    for args in (["init", "-q"], ["config", "user.email", "t@example.com"], ["config", "user.name", "t"]):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    init_desk(root)
    create(root, "TaskDocsDoc", TASK)
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<!doctype html><title>desk</title>", encoding="utf-8")
    server = make_server(root, 0, dist=dist)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", root
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _request(url: str, body: dict[str, Any] | None = None) -> tuple[int, str, str]:
    data = None if body is None else json.dumps(body).encode()
    headers = {} if body is None else {"Content-Type": "application/json"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers)) as response:
            return response.status, response.headers.get("Content-Type", ""), response.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("Content-Type", ""), exc.read().decode()


def _json(url: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
    status, _, text = _request(url, body)
    return status, json.loads(text)


def test_index_is_served_at_the_root(served: tuple[str, Path]) -> None:
    base, _ = served
    status, kind, text = _request(base + "/")
    assert (status, kind.split(";")[0]) == (200, "text/html")
    assert "<title>desk</title>" in text
    assert _request(base + "/nope.js")[0] == 404


def test_views_are_the_operations_own_json(served: tuple[str, Path]) -> None:
    base, root = served
    interface.message_send("cuerpo de la nota", title="Nota de prueba", root=str(root))
    views = (("board", ""), ("drawer", ""), ("inbox", ""), ("agents", ""), ("task", "&task=task-probar-el-flujo"))
    for vista, extra in views:
        status, got = _json(f"{base}/api/view?vista={vista}{extra}")
        task = "task-probar-el-flujo" if vista == "task" else ""
        want = jsonable(interface.view(vista, task, root=str(root)))  # type: ignore[arg-type]
        assert (vista, status, got) == (vista, 200, want)
    status, desks = _json(base + "/api/desk/list")
    assert status == 200 and desks == jsonable(interface.desk_list(root=str(root)))
    assert set(_json(base + "/api/config")[1]) == {"workbench_url", "inspect_url"}


def test_a_write_by_post_acknowledges_a_note_and_a_stale_version_is_a_conflict(served: tuple[str, Path]) -> None:
    base, root = served
    interface.message_send("cuerpo de la nota", title="Nota de prueba", root=str(root))
    note = _json(base + "/api/view?vista=inbox")[1]["notes"][0]
    stale = _json(base + "/api/message/ack", {"selector": note["id"], "version": "0" * 64})
    assert stale[0] == 409 and stale[1]["ok"] is False and stale[1]["error"]["type"] == "StaleVersion"
    assert (root / note["path"]).is_file()
    status, acked = _json(base + "/api/message/ack", {"selector": note["id"], "version": note["revision"]})
    assert (status, acked["id"], acked["status"]) == (200, note["id"], "deleted")
    assert not (root / note["path"]).exists()
    assert _json(base + "/api/view?vista=inbox")[1]["count"] == 0


def test_domain_errors_use_the_cli_envelope_and_verbs_are_enforced(served: tuple[str, Path]) -> None:
    base, root = served
    status, body = _json(base + "/api/message/ack", {"selector": "no-existe"})
    assert status == 400
    error = {"code": 1, "type": "OperationError", "message": "Unknown message: no-existe"}
    assert body == {"ok": False, "error": error}
    assert _json(base + "/api/message/ack")[0] == 405  # a write by GET
    assert _json(base + "/api/view?vista=board", {})[0] == 405  # a read by POST
    assert _json(base + "/api/view?vista=board&nope=1")[0] == 400  # not an argument
    assert _json(base + "/api/no/such")[0] == 404
    assert _json(base + "/api/view?vista=task")[1]["ok"] is False
    assert (root / "desk").is_dir()


def test_a_person_accepts_a_pending_review_by_post_and_a_stale_version_is_a_conflict(
    served: tuple[str, Path],
) -> None:
    base, root = served
    interface.review_record("task-probar-el-flujo", kind="bundle", operator="maquina", root=str(root))
    task = "&task=task-probar-el-flujo"
    receipt = _json(f"{base}/api/view?vista=task{task}")[1]["task"]["receipts"][0]
    assert receipt["verdict"] == "pending" and receipt["disposed_by"] == "" and len(receipt["revision"]) == 64
    body = {"review": receipt["id"], "verdict": "accepted", "reason": "ok", "by": "Ana"}
    stale = _json(base + "/api/review/dispose", {**body, "version": "0" * 64})
    assert stale[0] == 409 and stale[1]["error"]["type"] == "StaleVersion"
    assert _json(f"{base}/api/view?vista=task{task}")[1]["task"]["receipts"][0]["verdict"] == "pending"
    status, done = _json(base + "/api/review/dispose", {**body, "version": receipt["revision"]})
    assert (status, done["verdict"], done["disposed_by"]) == (200, "accepted", "Ana")
    after = _json(f"{base}/api/view?vista=task{task}")[1]["task"]["receipts"][0]
    assert (after["verdict"], after["disposed_by"], after["reason"]) == ("accepted", "Ana", "ok")
    assert after["disposed_at"]
