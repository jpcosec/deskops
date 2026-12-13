---
sldb:
  by: agent
  at: '2026-12-13T18:27:45Z'
  authority: generated
  via: create_document
id: task-desk-update-trackea-los-taskdoc-que-aparecen-en-desk-tasks-sin-pasar-por-add-task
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

# desk update trackea los TaskDoc que aparecen en desk/tasks sin pasar por add task

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Una tarea copiada o escrita en desk/tasks/ queda trackeada en el store con su modelo al correr deskops desk update --apply, y desk update no dice up to date mientras haya un TaskDoc sin trackear.

## Scope

_State what is in scope and what is out of scope._

Entra: el include o el chequeo de desk update que cubre desk/tasks/*.md y la elección del modelo (task_type del frontmatter). No entra: renombrar ids ni fusionar desks (receta en docs/operator-manual.md).

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/ops
- python -m pytest -q tests/arquitectura

## Done When

_Name the observable condition that makes the task complete._

Un test con un desk sintético copia una tarea a desk/tasks/, desk update la reporta como pendiente, --apply la trackea con su modelo y el board la muestra; la receta de fusión deja de necesitar el sldb docs track manual.
