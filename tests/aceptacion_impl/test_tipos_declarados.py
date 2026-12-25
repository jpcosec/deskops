"""C4b: los tipos de tarea son modelos declarados, no clases Python de deskops.

Especificación: la tarea C4b y la regla de JP del 16-12 (los documentos se tipan; un tipo de
tarea puede traer campos extra). Los siete tipos de fábrica los genera sldb desde
data/task_types.yaml; un desk agrega el suyo declarándolo con base TaskDoc.
"""

from __future__ import annotations

import json
import subprocess
import sys

from conftest import Desk

import deskops.models as models

FACTORY = {
    "TaskCodeDoc",
    "TaskDocsDoc",
    "TaskDebugDoc",
    "TaskRefactorDoc",
    "TaskDecisionDoc",
    "TaskAggregateDoc",
    "TaskExternalDoc",
}


def test_los_tipos_de_fabrica_no_son_clases_y_el_store_los_registra(desk: Desk) -> None:
    assert not FACTORY & set(dir(models)), "deskops.models no define clases por tipo de tarea"
    listed = subprocess.run(
        ["sldb", "models", "list", "--store", str(desk.root / ".sldb"), "--format", "json"],
        cwd=desk.root,
        capture_output=True,
        text=True,
    )
    assert listed.returncode == 0, listed.stderr
    names = {entry["name"] if isinstance(entry, dict) else str(entry) for entry in json.loads(listed.stdout)["models"]}
    assert FACTORY <= names


def test_un_desk_declara_task_ui_con_un_campo_extra_y_crea_una_tarea(desk: Desk) -> None:
    declare = (
        "import sys, sldb.api as api\n"
        "api.create_model(sys.argv[1], {'name': 'TaskUiDoc', 'base': 'TaskDoc',"
        " 'example': {'status': 'draft'}, 'fields': ["
        "{'name': 'task_type', 'type': 'str', 'enum': ['task.ui'], 'default': 'task.ui', 'description': 'UI task.'},"
        "{'name': 'screen', 'type': 'str', 'default': '', 'description': 'The screen it changes.'}]},"
        " pythonpath=sys.argv[2])\n"
    )
    made = subprocess.run(
        [sys.executable, "-c", declare, str(desk.root / ".sldb"), str(desk.root)],
        cwd=desk.root,
        capture_output=True,
        text=True,
    )
    assert made.returncode == 0, made.stderr

    task_id = desk.add_task("Pantalla de tablero", task_type="task.ui")
    desk.run("edit", "task", task_id, "screen", "Board")
    shown = json.loads(desk.run("show", "task", task_id, "--format", "json").stdout)
    assert shown["task_type"] == "task.ui" and shown["screen"] == "Board"
