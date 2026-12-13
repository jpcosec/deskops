---
sldb:
  by: agent
  at: '2026-12-13T05:03:41Z'
  authority: generated
  via: create_document
id: task-desk-update-retira-las-aristas-del-ciclo-de-vida-que-el-paquete-renombro-para-que-advance-no-tome-la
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

# desk update retira las aristas del ciclo de vida que el paquete renombró, para que advance no tome la vieja

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Que deskops desk update --apply retire del desk las aristas de ciclo de vida que el paquete ya no declara (p. ej. execution-/type-task_activates, renombradas a task_hands_to_testing), en vez de dejarlas junto a las nuevas.

## Scope

_State what is in scope and what is out of scope._

deskops desk update: comparar las aristas de desk/lifecycle con las que declara el paquete y retirar (con deskops retire o la operación equivalente) las que el paquete dejó de declarar; no tocar aristas propias del desk que el paquete nunca declaró.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/services/desk_sync (o donde desk update siembra desk/lifecycle)

## Validation

_List the checks required before this task can close._

- Test sintético: desk con la arista vieja → desk update --apply → la arista vieja ya no está y advance avanza
- La arista propia de un desk que el paquete nunca declaró sigue ahí

## Done When

_Name the observable condition that makes the task complete._

En un desk sintético con task_activates viejas, desk update --apply las retira y advance toma task_hands_to_testing sin pedir otra vez desk update.
