"""C8: el esquema de un tipo de tarea por HTTP, para una UI que no conoce el tipo.

Especificación: la tarea C8. Un tipo declarado en el desk (task.ui con un campo screen) sale en
GET /api/schema con sus campos propios y, pedido por tarea, con sus valores; y se edita con
POST /api/edit sin nada específico del tipo.
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

from conftest import Desk

from deskops.surfaces.http import make_server

DECLARE = (
    "import sys, sldb.api as api\n"
    "api.create_model(sys.argv[1], {'name': 'TaskUiDoc', 'base': 'TaskDoc', 'example': {'status': 'draft'}, 'fields': ["
    "{'name': 'task_type', 'type': 'str', 'enum': ['task.ui'], 'default': 'task.ui', 'description': 'UI task.'},"
    "{'name': 'screen', 'type': 'str', 'default': '', 'description': 'The screen it changes.'}]},"
    " pythonpath=sys.argv[2])\n"
)


def _get(base: str, path: str) -> dict:
    with urllib.request.urlopen(base + path) as response:
        return json.loads(response.read().decode())


def _post(base: str, path: str, body: dict) -> dict:
    headers = {"Content-Type": "application/json"}
    request = urllib.request.Request(base + path, data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(request) as response:
        return json.loads(response.read().decode())


def test_el_esquema_de_task_ui_sale_por_http_y_su_campo_se_edita(desk: Desk) -> None:
    made = subprocess.run(
        [sys.executable, "-c", DECLARE, str(desk.root / ".sldb"), str(desk.root)],
        cwd=desk.root,
        capture_output=True,
        text=True,
    )
    assert made.returncode == 0, made.stderr
    task_id = desk.add_task("Pantalla de tablero", task_type="task.ui")

    server = make_server(desk.root, 0, dist=Path(desk.root))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        by_type = _get(base, "/api/schema?task_type=task.ui")
        assert by_type["model"] == "TaskUiDoc"
        assert [(f["name"], f["description"]) for f in by_type["fields"]] == [("screen", "The screen it changes.")]

        _post(base, "/api/edit", {"subject": "task", "selector": task_id, "field": "screen", "value": "Board"})
        by_task = _get(base, f"/api/schema?task={task_id}")
        assert by_task["task_type"] == "task.ui" and by_task["fields"][0]["value"] == "Board"

        assert _get(base, "/api/schema?task_type=task.code")["fields"] == [], "un tipo de fábrica no agrega campos"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
