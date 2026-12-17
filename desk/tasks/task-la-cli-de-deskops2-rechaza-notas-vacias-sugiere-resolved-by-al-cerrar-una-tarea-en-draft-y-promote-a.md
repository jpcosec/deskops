---
sldb:
  by: agent
  at: '2026-12-17T23:22:30Z'
  authority: generated
  via: save_document_payload
id: task-la-cli-de-deskops2-rechaza-notas-vacias-sugiere-resolved-by-al-cerrar-una-tarea-en-draft-y-promote-a
status: active
summary: ''
tags: []
current_node: ritual-testing
history:
- task_hands_to_testing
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

Repo /home/jp/proyectos/SLDB_1/deskops. 1) deskops2/operations/mensajes.py, message_send: si body.strip() está vacío, OperationError('el cuerpo de la nota está vacío; escribe el mensaje') antes de tocar el desk destino. 2) deskops2/operations/closeout.py, closeout_commit: cuando la transición task_completes no se toma, el fix del OperationError nombra closeout verify, closeout resolved-by y closeout supersede (con una línea de cuándo usar cada una). 3) deskops2/operations/cajon.py, promote_inbox_to_drawer_task: parámetro inherits_from (str, opcional); si viene, la tarea creada lleva inherits_from: [<id>] y la tarea madre debe existir (OperationError si no). Tests nuevos en tests/aceptacion_impl/test_pedidos_mepu.py: test_nota_vacia_se_rechaza, test_closeout_en_draft_sugiere_resolved_by, test_promote_con_inherits_from.

## Validation

_List the checks required before this task can close._

- DESKOPS_IMPL=nuevo python -m pytest -q tests/aceptacion_impl/test_pedidos_mepu.py

## Done When

_Name the observable condition that makes the task complete._

tests/aceptacion_impl/test_pedidos_mepu.py tiene los tres tests y pasan con DESKOPS_IMPL=nuevo.
