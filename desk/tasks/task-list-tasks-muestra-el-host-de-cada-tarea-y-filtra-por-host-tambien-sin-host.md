---
sldb:
  by: agent
  at: '2026-12-18T05:50:46Z'
  authority: generated
  via: create_document
id: task-list-tasks-muestra-el-host-de-cada-tarea-y-filtra-por-host-tambien-sin-host
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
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

deskops list tasks agrega a cada tarea un campo host: el valor de su tag host:<valor>, o null si no tiene. Una opción --host <valor> deja solo las tareas con ese host, y --host none solo las que no tienen tag host. Sin --host la lista es la misma de hoy, con el campo host agregado.

## Scope

_State what is in scope and what is out of scope._

Entra: list_tasks y _summary en deskops/operations/interface.py, y un test nuevo. No entra: deskops next (recibe una tarea, no elige una), el Board, la UI, un campo nuevo en TaskDoc.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) test en tests/deskops/test_host.py con un desk temporal y tres tareas (tags host:robocop2, host:local, sin host): list_tasks(host='robocop2') da una, host='none' da la sin tag, sin host da tres y cada una trae host. 2) en _summary agregar host desde tags; en list_tasks un parámetro host. 3) correr el test.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_host.py

## Done When

_Name the observable condition that makes the task complete._

El test nuevo pasa y deskops list tasks --host none --root . responde en el repo deskops.
