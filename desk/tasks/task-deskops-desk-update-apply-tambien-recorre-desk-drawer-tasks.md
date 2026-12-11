---
sldb:
  by: agent
  at: '2026-12-11T23:05:13Z'
  authority: generated
  via: create_document
id: task-deskops-desk-update-apply-tambien-recorre-desk-drawer-tasks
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

# deskops desk update --apply también recorre desk/drawer/tasks

## Rationale

_Explain why this task exists or the business driver behind it._

_task_files solo mira desk/tasks/*.md (deskops/task_migrations.py:308), así que update no repara tareas del drawer con status deferred y current_node puesto (33 en la conciliación del 26-11), aunque legacy_state_migration ya decide ese caso; se arreglaron a mano con desk replace en ed6eba1b8.

## Goal

_Describe the concrete result this task must produce._

`deskops desk update --apply` incluye desk/drawer/tasks/*.md en la migración y deja esas tareas con current_node vacío y status deferred.

## Scope

_State what is in scope and what is out of scope._

Entra: _task_files y los dos usos en task_migrations (líneas 343 y 474). No entra: permitir current_node en `deskops edit task` ni mover tareas del drawer a desk/tasks.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/task_migrations.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_cli.py

## Done When

_Name the observable condition that makes the task complete._

Un test con una tarea del drawer en estado legacy muestra que desk update --apply la repara en el sitio.
