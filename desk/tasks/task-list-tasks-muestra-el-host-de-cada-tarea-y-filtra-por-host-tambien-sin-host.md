---
sldb:
  by: agent
  at: '2026-12-18T05:55:22Z'
  authority: generated
  via: save_document_payload
id: task-list-tasks-muestra-el-host-de-cada-tarea-y-filtra-por-host-tambien-sin-host
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 2cff2ed18
- tests/deskops/test_host.py
- desk/atoms/atom-la-maquina-de-una-tarea-es-su-tag-host-valor-y-list-tasks-la-muestra-y-filtra.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-deskops-list-tasks-y-deskops-next-filtran-por-maquina-con-host-tag-host-valor-y-la-salida-de-list-ta.md
---

# list tasks muestra el host de cada tarea y filtra por host, también sin host

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

deskops list tasks agrega a cada tarea un campo host (en JSON y en texto, porque el CLI y el MCP salen de la firma de la operación): el valor de su tag host:<valor>; si tiene varios, el primero en orden alfabético; si no tiene, o su único tag es host:none, host es null. Un parámetro host de list_tasks (que el CLI expone solo como --host) deja solo las tareas con ese host, y host='none' solo las que tienen host null. Sin host la lista es la de hoy, con el campo host agregado.

## Scope

_State what is in scope and what is out of scope._

Entra: list_tasks y _summary en deskops/operations/interface.py, y un test nuevo. No entra: deskops next (recibe una tarea, no elige una), el Board, la UI, un campo nuevo en TaskDoc.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) crear tests/deskops/test_host.py (no existe), con el mismo fixture desk que tests/deskops/test_flujo.py (git init, init_desk, create(root, 'TaskDocsDoc', {...})) y tres tareas: tags ['host:robocop2'], ['host:local'] y []. Asserts sobre interface.list_tasks(root=..., host=...): host='robocop2' da una tarea con host 'robocop2'; host='none' da solo la sin tag con host None; sin host da las tres y cada una trae la clave host. 2) en interface.py: _summary agrega host desde tags; list_tasks recibe host: str = '' y filtra. Nada más: el CLI se arma solo desde la firma. 3) correr la Validation.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_host.py

## Done When

_Name the observable condition that makes the task complete._

tests/deskops/test_host.py pasa, y deskops list tasks --host none --root . en el repo deskops termina sin error y cada línea muestra host.
