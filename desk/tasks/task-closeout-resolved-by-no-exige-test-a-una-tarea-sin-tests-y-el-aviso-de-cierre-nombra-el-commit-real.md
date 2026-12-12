---
sldb:
  by: agent
  at: '2026-12-12T19:53:57Z'
  authority: generated
  via: create_document
id: task-closeout-resolved-by-no-exige-test-a-una-tarea-sin-tests-y-el-aviso-de-cierre-nombra-el-commit-real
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

# closeout resolved-by no exige --test a una tarea sin tests y el aviso de cierre nombra el commit real

## Rationale

_Explain why this task exists or the business driver behind it._

Al cerrar marcado (2026-12-12, w6Y:p8): resolved-by exigió --test a una task.aggregate sin tests, y hubo que cerrarla con closeout verify + commit --no-run. Además supersede imprimió 'Closing commit f2dd7d4c9f3f' pero el commit que quedó fue 0c2ce32: el sha del aviso no es el del commit final.

## Goal

_Describe the concrete result this task must produce._

resolved-by pide --test solo cuando el tipo de la tarea declara evidencia de tests (closeout_evidence); y resolved-by, supersede y retire imprimen el sha del commit que queda en HEAD al terminar.

## Scope

_State what is in scope and what is out of scope._

Entra: la regla de --test según la evidencia declarada del tipo, el sha impreso en los tres modos, tests. No entra: cambiar qué evidencia declara cada tipo.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/services/closure.py, deskops/cli/commands/closeout.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_closeout.py tests/test_closeout_cli.py

## Done When

_Name the observable condition that makes the task complete._

Test: una task.aggregate se cierra con resolved-by sin --test. Test: el sha impreso por supersede y resolved-by es git rev-parse HEAD tras el comando. Fallan sin el cambio.
