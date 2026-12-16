---
id: task-sin-herencia-de-criterio-doctor-avisa-si-una-hija-repite-el-done-when-o-la-validation-de-su-aggregate
status: deferred
summary: ''
tags:
- source:inbox
current_node: ''
history: []
references: []
depends_on: []
pills: []
files: []
pointers: []
task_type: ''
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Sin herencia de criterio: doctor avisa si una hija repite el Done When o la Validation de su aggregate

## Rationale

_Explain why this task exists or the business driver behind it._

Promoted from the inbox note `desk/inbox/20261216-134451-suggestion-sin-herencia-de-criterio-doctor-avisa-si-una-hija-repite-el-done-when-o-la-validation-de-su-aggregate.md`.

## Goal

_Describe the concrete result this task must produce._

Triage and resolve the inbox message promoted from `desk/inbox/20261216-134451-suggestion-sin-herencia-de-criterio-doctor-avisa-si-una-hija-repite-el-done-when-o-la-validation-de-su-aggregate.md`.

## Scope

_State what is in scope and what is out of scope._

_Describe the incoming message with enough evidence to triage._

`doctor` avisa cuando el Done When o la Validation de una hija repite los de su aggregate. `inherit_acceptance_context` sigue en false por defecto, y `add task` no copia el criterio del padre.

Desde antonia-lab, 16-12, por orden de JP. Contexto: UI-C5-S son 14 microtareas de pantalla bajo una macro, con F2 como fase de pruebas. Cada pantalla pasó entre el 60 y el 80 % de su tiempo esperando pruebas pesadas (navegador por todas las rutas, capturas, check completo, duplicación de todo el repo). El criterio de la macro se copió en cada micro, y el encargo del ejecutor lo armaba un script del coordinador fuera de deskops.

## Implementation Path

_Outline the expected implementation route or affected surface._

To be defined when the task is promoted.

## Validation

_List the checks required before this task can close._

- 

## Done When

_Name the observable condition that makes the task complete._

The message is resolved, answered, or promoted into active work.
