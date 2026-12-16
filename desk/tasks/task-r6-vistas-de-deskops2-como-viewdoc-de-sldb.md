---
sldb:
  by: agent
  at: '2026-12-16T00:51:52Z'
  authority: generated
  via: create_document
id: task-r6-vistas-de-deskops2-como-viewdoc-de-sldb
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-r4-operaciones-del-flujo-en-deskops2-crear-editar-avanzar-revisar-y-cerrar
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/reescritura-deskops/README.md
---

# R6 Vistas de deskops2 como ViewDoc de sldb

## Rationale

_Explain why this task exists or the business driver behind it._

Las vistas son consultas sobre el store; hoy son 1.000 líneas de código.

## Goal

_Describe the concrete result this task must produce._

board, task, drawer, inbox y agents se declaran como ViewDoc y deskops2 view las corre; el contrato de superficies.md se mantiene; 300 líneas o menos de Python.

## Scope

_State what is in scope and what is out of scope._

Dentro: las cinco vistas, la revision (ETag) y errors. Fuera: la UI de graph_ui (la ajusta su dueño si cambia el contrato).

## Implementation Path

_Outline the expected implementation route or affected surface._

Si a sldb le falta algo para expresar una vista, pedirlo en su inbox antes de escribirlo en deskops.

## Validation

_List the checks required before this task can close._

- DESKOPS_IMPL=nuevo python -m pytest -q tests/aceptacion_impl -k vista

## Done When

_Name the observable condition that makes the task complete._

DESKOPS_IMPL=nuevo pasa los tests de aceptación de vistas y graph_ui carga el board contra deskops2.
