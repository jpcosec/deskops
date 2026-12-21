---
sldb:
  by: agent
  at: '2026-12-21T22:22:54Z'
  authority: generated
  via: create_document
id: task-doctor-valida-cada-tarea-contra-su-modelo-y-sync-pone-al-d-a-los-clones-base
status: deferred
summary: ''
tags:
- source:inbox
current_node: ''
history: []
references: []
depends_on: []
pills: []
files: []
pointers: []
task_type: ''
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# doctor valida cada tarea contra su modelo y sync pone al día los clones base

## Rationale

_Explain why this task exists or the business driver behind it._

Promoted from the inbox note `desk/inbox/20261221-192227-suggestion-doctor-valida-cada-tarea-contra-su-modelo-y-sync-pone-al-d-a-los-clones-base.md`.

## Goal

_Describe the concrete result this task must produce._

Triage and resolve the inbox message promoted from `desk/inbox/20261221-192227-suggestion-doctor-valida-cada-tarea-contra-su-modelo-y-sync-pone-al-d-a-los-clones-base.md`.

## Scope

_State what is in scope and what is out of scope._

Pedido de Governance 20261121-040358 que no entra en deskops sync. (1) doctor debe validar cada tarea contra su modelo: cinco tareas inválidas en shared_llm-gateway (status superseded o deferred con history vacío, o draft con historia de closeout) pasaban con 'Desk is healthy', y una sola inválida bota 'sldb find'. (2) Puesta al día automática: deskops sync solo informa; falta un modo que avance por fast-forward los clones base limpios y actualice el catálogo de la máquina coordinadora.

## Implementation Path

_Outline the expected implementation route or affected surface._

To be defined when the task is promoted.

## Validation

_List the checks required before this task can close._

- 

## Done When

_Name the observable condition that makes the task complete._

The message is resolved, answered, or promoted into active work.
