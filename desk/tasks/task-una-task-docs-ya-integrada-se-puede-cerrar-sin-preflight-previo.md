---
sldb:
  by: agent
  at: '2026-12-11T23:05:12Z'
  authority: generated
  via: create_document
id: task-una-task-docs-ya-integrada-se-puede-cerrar-sin-preflight-previo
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

# Una task.docs ya integrada se puede cerrar sin preflight previo

## Rationale

_Explain why this task exists or the business driver behind it._

`deskops review dispose --verdict accepted` fue denegado al agente y `advance` de una task.docs integrada exige preflight accepted/intact (rule-activation-task-docs), así que no hay vía de cierre para una tarea ejecutada sin preflight: DOC-13 a DOC-18 en MEPU y una task.docs de hbc_latina (PR #1) terminaron cerradas con supersede, que dice «subject no longer exists» cuando el trabajo sí se hizo.

## Goal

_Describe the concrete result this task must produce._

Existe una vía declarada para cerrar una task.docs integrada sin preflight (dispose aceptado con motivo, o resolved-by con la evidencia de Validation), sin pasar por supersede.

## Scope

_State what is in scope and what is out of scope._

Entra: la regla de activación de task.docs, review dispose y la evidencia que resolved-by acepta para task.docs. No entra: relajar el preflight para task.code ni los tests de otros toolchains (tarea hermana de la compuerta).

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/services/review.py, deskops/services/closure.py, deskops/services/closeout_gates.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_closeout_gates.py tests/test_review_command.py tests/test_closeout_resolved_by.py

## Done When

_Name the observable condition that makes the task complete._

Un test cierra una task.docs integrada sin preflight por la vía nueva, y supersede ya no es la única salida para ese caso.
