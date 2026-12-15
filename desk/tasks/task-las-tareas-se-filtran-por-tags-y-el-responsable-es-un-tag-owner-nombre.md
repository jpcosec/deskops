---
sldb:
  by: agent
  at: '2026-12-15T04:19:03Z'
  authority: generated
  via: create_document
id: task-las-tareas-se-filtran-por-tags-y-el-responsable-es-un-tag-owner-nombre
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-deskops-sin-legacy-fuera-los-shims-de-la-raiz-graph-ui-migrado-y-la-suite-vieja-retirada
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Las tareas se filtran por tags y el responsable es un tag owner:<nombre>

## Rationale

_Explain why this task exists or the business driver behind it._

JP 2026-12-15: hay que poder filtrar las tareas por tags y dejar responsables; la UI (maqueta en dev/ui-mock) lo muestra en el Board. Ya existe el patrón: el namespace host y deskops list tasks --host.

## Goal

_Describe the concrete result this task must produce._

deskops list tasks y deskops next aceptan --tag <namespace:valor> (repetible, AND), --host queda como alias de --tag host:<valor>, y el store declara el namespace owner para el responsable de una tarea.

## Scope

_State what is in scope and what is out of scope._

Entra: namespace owner en tag_namespaces (definición, scope_note, ejemplos owner:jp), flag --tag en list tasks y next generalizando el filtro de host, --host como alias, tests. Sale: la UI, permisos por responsable, asignación automática.

## Implementation Path

_Outline the expected implementation route or affected surface._

Leer cómo se implementa --host hoy y generalizarlo a cualquier namespace declarado; declarar owner con deskops/sldb (no a mano en store.yaml).

## Validation

_List the checks required before this task can close._

- python -m pytest tests -q -k 'tag or host'

## Done When

_Name the observable condition that makes the task complete._

deskops list tasks --tag owner:jp lista solo las de ese responsable; --tag host:local --tag layer:cli combina en AND; --host sigue funcionando; tests en verde.
