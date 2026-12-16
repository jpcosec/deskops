---
sldb:
  by: agent
  at: '2026-12-16T01:00:31Z'
  authority: generated
  via: save_document_payload
id: task-r4-operaciones-del-flujo-en-deskops2-crear-editar-avanzar-revisar-y-cerrar
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-r3-una-sola-declaracion-de-operaciones-genera-el-cli-y-el-mcp-de-deskops
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/reescritura-deskops/README.md
---

# R4 Operaciones del flujo en deskops2: crear, editar, avanzar, revisar y cerrar

## Rationale

_Explain why this task exists or the business driver behind it._

Es el corazón del flujo: la tarea con compuertas, recibos y cierre con evidencia.

## Goal

_Describe the concrete result this task must produce._

deskops2 implementa add/edit/list/show por tipo, next, advance (y --back), review preflight/bundle/node/doc/record/dispose/status, closeout verify/commit/resolved-by/supersede/retire/defer, en 1.800 líneas o menos, apoyándose en las reglas como datos.

## Scope

_State what is in scope and what is out of scope._

Dentro: lo de ciclo-de-vida.md y la sección de operaciones de crear, mover, revisar y cerrar. Fuera: integrate (sale), átomos y mensajería (R5), vistas (R6).

## Implementation Path

_Outline the expected implementation route or affected surface._

El cierre verifica la evidencia y escribe recibos; las compuertas las evalúa sldb. El commit de cierre agrega solo lo que escribió el cierre, más el retiro de las carpetas de recibos de tareas cerradas antes (formato.md §1).

## Validation

_List the checks required before this task can close._

- DESKOPS_IMPL=nuevo python -m pytest -q -n 2 tests/aceptacion_impl -k 'tarea or ciclo or revision or cierre'

## Done When

_Name the observable condition that makes the task complete._

DESKOPS_IMPL=nuevo pasa los tests de aceptación de creación, ciclo de vida, revisión y cierre; el código de R4 mide 1.800 líneas o menos.
