---
sldb:
  by: agent
  at: '2026-12-11T23:05:09Z'
  authority: generated
  via: create_document
id: task-deskops-next-nombra-las-dependencias-abiertas-y-deskops-list-tasks-muestra-titulo-y-depends-on
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-deskops-list-tasks-y-deskops-next-filtran-por-maquina-con-host-y-la-salida-muestra-el-host
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# deskops next nombra las dependencias abiertas y deskops list tasks muestra título y depends_on

## Rationale

_Explain why this task exists or the business driver behind it._

`deskops next` sobre una microtarea dice que la bloquea la regla de activación por recibos pero no nombra la macro sin cerrar, y `list tasks` imprime id, estado y nodo sin título (deskops/cli/commands/operations.py:308), así que un plan de macros y microtareas no se puede leer.

## Goal

_Describe the concrete result this task must produce._

next lista las dependencias abiertas por id y título cuando frenan una tarea, y list tasks agrega columna de título (y una vista en árbol macro→microtareas o --format con depends_on).

## Scope

_State what is in scope and what is out of scope._

Entra: la salida de next y de list tasks y sus goldens. No entra: el filtro --host de la tarea del drawer task-deskops-list-tasks-y-deskops-next-filtran-por-maquina-con-host-tag-host-valor-y-la-salida-de-list-ta, que toca la misma salida y va antes o junto.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/cli/commands/operations.py, deskops/services/tasks.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_cli.py

## Done When

_Name the observable condition that makes the task complete._

Un test con macro y microtarea muestra en next la dependencia abierta por id y título, y list tasks muestra el título de cada tarea.
