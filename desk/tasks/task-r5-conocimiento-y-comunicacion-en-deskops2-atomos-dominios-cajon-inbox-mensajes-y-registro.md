---
sldb:
  by: agent
  at: '2026-12-16T00:51:50Z'
  authority: generated
  via: create_document
id: task-r5-conocimiento-y-comunicacion-en-deskops2-atomos-dominios-cajon-inbox-mensajes-y-registro
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-r3-una-sola-declaracion-de-operaciones-genera-el-cli-y-el-mcp-de-deskops
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/reescritura-deskops/README.md
---

# R5 Conocimiento y comunicación en deskops2: átomos, dominios, cajón, inbox, mensajes y registro

## Rationale

_Explain why this task exists or the business driver behind it._

Completa las operaciones de uso diario que no son el ciclo de la tarea.

## Goal

_Describe the concrete result this task must produce._

deskops2 implementa atoms (create, split, merge, delete, validate, citations, proto, crossroad, tree, type, add-namespace), drawer remove, issue list/close, message send/list/read/ack/wake, repo register/remove/whoami y owner, en 1.200 líneas o menos.

## Scope

_State what is in scope and what is out of scope._

Dentro: lo de operaciones.md para esas familias. Fuera: promote inbox-to-drawer-task (se retira), reorganize y tags migrate (legado).

## Implementation Path

_Outline the expected implementation route or affected surface._

message send escribe y commitea la nota en el repo destino; el registro del ecosistema es un desk aparte (formato.md §12).

## Validation

_List the checks required before this task can close._

- DESKOPS_IMPL=nuevo python -m pytest -q -n 2 tests/aceptacion_impl -k 'atom or drawer or inbox or message or repo'

## Done When

_Name the observable condition that makes the task complete._

DESKOPS_IMPL=nuevo pasa los tests de aceptación de átomos, cajón, inbox, mensajes y registro; el código de R5 mide 1.200 líneas o menos.
