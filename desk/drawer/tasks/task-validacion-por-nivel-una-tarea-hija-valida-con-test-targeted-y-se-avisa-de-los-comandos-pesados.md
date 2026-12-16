---
id: task-validacion-por-nivel-una-tarea-hija-valida-con-test-targeted-y-se-avisa-de-los-comandos-pesados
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

# Validación por nivel: una tarea hija valida con test targeted y se avisa de los comandos pesados

## Rationale

_Explain why this task exists or the business driver behind it._

Promoted from the inbox note `desk/inbox/20261216-134447-suggestion-validaci-n-por-nivel-una-tarea-hija-valida-con-test-targeted-y-se-avisa-de-los-comandos-pesados.md`.

## Goal

_Describe the concrete result this task must produce._

Triage and resolve the inbox message promoted from `desk/inbox/20261216-134447-suggestion-validaci-n-por-nivel-una-tarea-hija-valida-con-test-targeted-y-se-avisa-de-los-comandos-pesados.md`.

## Scope

_State what is in scope and what is out of scope._

_Describe the incoming message with enough evidence to triage._

Una tarea hija de un aggregate valida con `deskops test targeted`. `add task` y `doctor` avisan si su Validation trae comandos pesados, según una lista configurable en desk/config.json: navegador/playwright, e2e, capturas, make check completo, mediciones, mutaciones.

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
