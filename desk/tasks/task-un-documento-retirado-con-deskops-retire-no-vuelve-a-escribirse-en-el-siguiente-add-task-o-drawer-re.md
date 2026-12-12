---
sldb:
  by: agent
  at: '2026-12-12T16:00:50Z'
  authority: generated
  via: create_document
id: task-un-documento-retirado-con-deskops-retire-no-vuelve-a-escribirse-en-el-siguiente-add-task-o-drawer-re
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

# Un documento retirado con deskops retire no vuelve a escribirse en el siguiente add task o drawer remove

## Rationale

_Explain why this task exists or the business driver behind it._

En MEPU (2026-12-12) deskops add task y drawer remove vuelven a escribir desk/contexts/pills.md y desk/runtimes/runtime-pi-deepseek-flash.md después de retirarlos con deskops retire --force: el retiro no persiste (nota 20261212-053123-unclear-deskops-add-task-y-drawer-remove-vuelve-a-escribir-desk-contexts-pills).

## Goal

_Describe the concrete result this task must produce._

Lo que deskops siembra por defecto (contexts, runtimes) no se resiembra si fue retirado: el retiro queda registrado y ensure_workspace lo respeta.

## Scope

_State what is in scope and what is out of scope._

Entra: que la siembra consulte el registro de retiros (retirements.jsonl) o el store antes de escribir, con test. No entra: cambiar qué se siembra.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/workspace

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_retire_cli.py tests/test_workspace.py

## Done When

_Name the observable condition that makes the task complete._

Test: retirar un documento sembrado y correr add task y drawer remove; el archivo no reaparece. Falla sin el cambio.
