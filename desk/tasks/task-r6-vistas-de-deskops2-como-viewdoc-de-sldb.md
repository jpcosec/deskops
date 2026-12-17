---
sldb:
  by: agent
  at: '2026-12-17T15:06:03Z'
  authority: generated
  via: save_document_payload
id: task-r6-vistas-de-deskops2-como-viewdoc-de-sldb
status: active
summary: ''
tags: []
current_node: ritual-testing
history:
- task_hands_to_testing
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

Las vistas board, task, drawer e inbox de deskops2 se declaran como ViewDoc y deskops2 view las corre con run_view de sldb (agents queda como está: pasa a RunDoc en R7); la salida JSON de las cuatro no cambia; el Python de vistas (deskops2/operations/vistas.py, _vistas_forma.py y flujo.py, que arma la vista del flujo BPMN) queda en 300 líneas o menos en total.

## Scope

_State what is in scope and what is out of scope._

Dentro: las cuatro vistas board, task, drawer e inbox; la revisión (ETag) de task e inbox tomada de la version por fila que da run_view; las secciones anidadas con within; y los errores. La vista agents no se toca en R6 (pasa a RunDoc en R7). La tarea usada para el snapshot de task es la primera de deskops list tasks. Fuera: la UI (ui/) no se toca; si cambia el contrato JSON, la tarea falla.

## Implementation Path

_Outline the expected implementation route or affected surface._

["Guardar la salida JSON actual de deskops2 view board, task (una tarea), drawer e inbox en runs/goldens/r6-antes/ y medir wc -l de los tres archivos", "Declarar board, task, drawer e inbox como ViewDoc en deskops2/data/views", "Mover a la declaración owner/host (computed tag_prefix), estado de evidencias (computed expr), orden de gates (order) y campos de vecinos", "ETag desde la version por fila de run_view", "Borrar el Python sin uso", "Comparar la salida JSON con runs/goldens/r6-antes/ y medir líneas"]

## Validation

_List the checks required before this task can close._

- DESKOPS_IMPL=nuevo python -m pytest -q tests/aceptacion_impl -k vista
- wc -l deskops2/operations/vistas.py deskops2/operations/_vistas_forma.py deskops2/operations/flujo.py

## Done When

_Name the observable condition that makes the task complete._

Los tests de aceptación de vistas pasan con DESKOPS_IMPL=nuevo, la salida JSON de board, task, drawer e inbox es igual a runs/goldens/r6-antes/, y wc -l de los tres archivos suma 300 o menos.
