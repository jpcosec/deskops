---
sldb:
  by: agent
  at: '2026-12-14T20:47:52Z'
  authority: generated
  via: create_document
id: task-deskops-review-doc-revisa-en-frio-un-documento-cualquiera-de-un-store-no-solo-tareas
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

# deskops review doc revisa en frío un documento cualquiera de un store, no solo tareas

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Nota desk/inbox/20261211-200327 (antonia-lab): deskops review sirve solo para tareas y nodos de dag. Pedido: deskops review doc <Modelo:nombre> [--store S] que dé al revisor solo el documento compuesto (sldb docs compose) y lo que enlaza a un salto, y devuelva lo mismo que preflight (reformulación, ambigüedades, dry-run).

## Scope

_State what is in scope and what is out of scope._

deskops/surfaces/cli y el armado del bundle de revisión; test con un store sintético y un runtime stub.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/ops

## Done When

_Name the observable condition that makes the task complete._

deskops review doc sobre un documento sintético arma un bundle con el documento compuesto y sus vecinos a un salto y registra el recibo
