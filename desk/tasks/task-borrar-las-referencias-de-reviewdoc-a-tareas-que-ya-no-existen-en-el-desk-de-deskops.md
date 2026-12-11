---
sldb:
  by: agent
  at: '2026-12-11T23:05:06Z'
  authority: generated
  via: create_document
id: task-borrar-las-referencias-de-reviewdoc-a-tareas-que-ya-no-existen-en-el-desk-de-deskops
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
task_type: task.docs
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Borrar las referencias de ReviewDoc a tareas que ya no existen en el desk de deskops

## Rationale

_Explain why this task exists or the business driver behind it._

Al leer el desk de deskops aparecieron 947 aristas subject de ReviewDoc hacia tareas que ya no están en el store (sldb edges unresolved) más 56 references que no apuntan a documentos. JP (2026-12-07): se borran, con retire/closeout por el agente del desk.

## Goal

_Describe the concrete result this task must produce._

Las aristas subject y references rotas salen de desk/reviews/ y de las tareas que las citan, usando la CLI de deskops, y `sldb edges unresolved` deja de listarlas en este checkout.

## Scope

_State what is in scope and what is out of scope._

Entra: la limpieza en el desk de deskops con la lista de `sldb edges unresolved`. No entra: cambiar cómo se generan los ReviewDoc ni los recibos huérfanos de tareas cerradas (punto 6 de la nota de limpieza masiva).

## Implementation Path

_Outline the expected implementation route or affected surface._

desk/reviews

## Validation

_List the checks required before this task can close._

- sldb edges unresolved --store .sldb || true

## Done When

_Name the observable condition that makes the task complete._

`sldb edges unresolved` en el checkout de deskops ya no lista subject de ReviewDoc hacia tareas inexistentes ni las 56 references muertas.
