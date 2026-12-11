---
sldb:
  by: agent
  at: '2026-12-11T23:04:28Z'
  authority: generated
  via: create_document
id: task-deskops-list-tasks-y-deskops-next-filtran-por-maquina-con-host-y-la-salida-muestra-el-host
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

# deskops list tasks y deskops next filtran por máquina con --host y la salida muestra el host

## Rationale

_Explain why this task exists or the business driver behind it._

La tarea no tiene dónde decir en qué máquina corre de forma usable: en ftcourier se marca con tags host:robocop2 / host:local, el namespace host ya está declarado (FLAT_NAMESPACES en deskops/atom_tags.py), pero list tasks y next no lo filtran ni lo muestran.

## Goal

_Describe the concrete result this task must produce._

`deskops list tasks --host <valor>` lista solo las tareas con tag host:<valor> (--host none, las que no tienen), la salida de texto agrega el host de cada tarea (o «-») y la json un campo host; `deskops next` sin task_id acepta --host y elige solo entre tareas de ese host. Sin --host, lo mismo que hoy más la columna.

## Scope

_State what is in scope and what is out of scope._

Entra: list_tasks en deskops/services/tasks.py, los comandos list y next de deskops/cli, goldens y tests/test_cli.py. No entra: el Board, un campo nuevo en TaskDoc, un ejecutor por tarea ni deskops runtime workers.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/services/tasks.py, deskops/cli/commands/operations.py, tests/test_cli.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_cli.py tests/test_output_goldens.py

## Done When

_Name the observable condition that makes the task complete._

Los tests test_list_tasks_filters_by_host, test_list_tasks_host_none, test_list_tasks_json_has_host y test_next_filters_by_host pasan sobre un desk temporal con tres tareas (robocop2, local, sin host).
