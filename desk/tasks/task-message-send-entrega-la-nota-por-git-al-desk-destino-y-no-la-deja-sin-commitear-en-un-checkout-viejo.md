---
sldb:
  by: agent
  at: '2026-12-15T21:06:41Z'
  authority: generated
  via: create_document
id: task-message-send-entrega-la-nota-por-git-al-desk-destino-y-no-la-deja-sin-commitear-en-un-checkout-viejo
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

# message send entrega la nota por git al desk destino y no la deja sin commitear en un checkout viejo

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Nota de deskops (20261214-183407): en robocop2 el registro resuelve specir y deskops a checkouts viejos (166 y 99 commits atrás); message send escribe la nota como archivo sin commitear allí y nunca llega al desk que se trabaja. Pasó también con antonia-lab, que dejó una alerta sin commitear en ~/herramientas/sldb. Diseñar y hacer: message send commitea la nota (y su track) en el checkout destino si está limpio y al día con su origin, o avisa en voz alta y no escribe si está atrás o sucio; el registro de proyectos se puede corregir por CLI.

## Scope

_State what is in scope and what is out of scope._

message send, registro de proyectos; tests con dos repos git sintéticos.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/ops

## Done When

_Name the observable condition that makes the task complete._

Test: con un destino atrasado respecto de su origin, message send falla con un mensaje que nombra el checkout; con uno al día, la nota queda commiteada
