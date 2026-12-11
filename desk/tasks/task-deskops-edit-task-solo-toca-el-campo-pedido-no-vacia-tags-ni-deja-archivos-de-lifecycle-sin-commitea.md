---
sldb:
  by: agent
  at: '2026-12-11T23:05:07Z'
  authority: generated
  via: create_document
id: task-deskops-edit-task-solo-toca-el-campo-pedido-no-vacia-tags-ni-deja-archivos-de-lifecycle-sin-commitea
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

# deskops edit task solo toca el campo pedido: no vacía tags ni deja archivos de lifecycle sin commitear

## Rationale

_Explain why this task exists or the business driver behind it._

Editar references vació el campo tags (antes workspace:desk y artifact:task) y reponerlo con `edit task tags` no hacía nada (visto en MEPU REG-13 commit 3b53b21bd, LAT-1, EST-1). En hbc_latina, tras un edit aparecieron desk/lifecycle/*.md nuevos sin trackear y cambió .sldb/core/models/TaskDocsDoc.yaml, como efecto colateral sin avisar. La edición pasa por edit_artifact_field (deskops/doc_access.py:1095).

## Goal

_Describe the concrete result this task must produce._

Editar un campo de una tarea cambia solo ese campo (tags intactos, y reponer tags funciona), y un edit no deja archivos de lifecycle sin commitear ni reescribe modelos sin decirlo.

## Scope

_State what is in scope and what is out of scope._

Entra: edit_artifact_field y el pedido de tags en `deskops edit task`, más tests de regresión sobre un desk temporal. No entra: la vía de cierre de task.docs sin preflight ni el commit que deja cada edit (siguen siendo commits del agente).

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/doc_access.py, deskops/services/replace.py, deskops/services/tasks.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_cli.py

## Done When

_Name the observable condition that makes the task complete._

Un test edita references y tags queda igual, otro repone tags tras vaciarlos, y un edit no deja archivos nuevos sin trackear en el worktree.
