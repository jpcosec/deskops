---
sldb:
  by: agent
  at: '2026-12-17T23:17:53Z'
  authority: generated
  via: create_document
id: task-la-cli-de-deskops2-rechaza-notas-vacias-sugiere-resolved-by-al-cerrar-una-tarea-en-draft-y-promote-a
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
from_drawer: desk/drawer/plans/pedidos-de-mepu-16-12/README.md
---

# La CLI de deskops2 rechaza notas vacías, sugiere resolved-by al cerrar una tarea en draft y promote acepta --inherits-from

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Tres arreglos que pidió MEPU (16-12): message send rechaza un cuerpo vacío con un error que nombra el problema; closeout commit sobre una tarea que no está en ready_for_closeout sugiere closeout resolved-by o supersede en el mensaje de error; promote inbox-to-drawer-task acepta --inherits-from <tarea> y deja el ítem colgado de esa tarea.

## Scope

_State what is in scope and what is out of scope._

deskops2/operations (mensajes, cierre, cajón) y sus tests de aceptación. No toca el paquete viejo deskops/.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- DESKOPS_IMPL=nuevo python -m pytest -q tests/aceptacion_impl -k 'vacia or resolved_by or inherits_from'

## Done When

_Name the observable condition that makes the task complete._

Los tres casos tienen un test de aceptación en verde con DESKOPS_IMPL=nuevo.
