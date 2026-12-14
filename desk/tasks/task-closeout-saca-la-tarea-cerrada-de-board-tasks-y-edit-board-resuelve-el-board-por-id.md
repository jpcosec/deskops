---
sldb:
  by: agent
  at: '2026-12-14T15:03:50Z'
  authority: generated
  via: create_document
id: task-closeout-saca-la-tarea-cerrada-de-board-tasks-y-edit-board-resuelve-el-board-por-id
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
---

# closeout saca la tarea cerrada de Board.tasks y edit board resuelve el board por id

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Al cerrar una tarea (closeout commit, resolved-by, supersede, retire), su ruta sale de Board.tasks en el mismo commit de cierre, sin dejar rutas muertas (specir tenía 4, graph_ui y marcado 1). Y 'deskops edit board board-001 ...' resuelve el board por su id además de por su ruta. Nota del inbox 20261214-120332-suggestion-closeout-no-saca-la-tarea-cerrada-de-board-tasks (w6Y:p8).

## Scope

_State what is in scope and what is out of scope._

deskops: el cierre que borra la tarea y la resolución del selector de edit board. Tests que fallen sin el arreglo, con un desk sintético.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/ops tests/operations

## Done When

_Name the observable condition that makes the task complete._

Tras cerrar una tarea por cada modo, Board.tasks no la nombra; edit board por id funciona
