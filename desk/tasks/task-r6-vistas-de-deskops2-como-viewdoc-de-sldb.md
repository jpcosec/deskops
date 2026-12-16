---
sldb:
  by: agent
  at: '2026-12-16T11:34:03Z'
  authority: generated
  via: save_document_payload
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

Las vistas corren sobre ViewDoc con run_view (d2ff5b5c7). Pendiente, en una sola pasada cuando sldb sume 'within': (1) ETag de task e inbox = version por fila de run_view (sldb ebac2ad6e); (2) agents lee los RunDoc de R7, no index.jsonl; (3) mover al ViewDoc owner/host (computed tag_prefix, sldb d8570e238), estado de evidencias (computed expr), orden de gates (order), campos de vecinos (edges fields, 5b284e31d) y fases anidadas (within, pendiente en sldb), y bajar Python a ~220 líneas. Al terminar, avisar a sldb por nota para cerrar su ciclo.

## Validation

_List the checks required before this task can close._

- DESKOPS_IMPL=nuevo python -m pytest -q tests/aceptacion_impl -k vista

## Done When

_Name the observable condition that makes the task complete._

DESKOPS_IMPL=nuevo pasa los tests de aceptación de vistas y graph_ui carga el board contra deskops2.
