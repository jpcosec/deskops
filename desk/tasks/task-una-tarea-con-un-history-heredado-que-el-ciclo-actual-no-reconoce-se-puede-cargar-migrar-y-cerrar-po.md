---
sldb:
  by: agent
  at: '2026-12-15T21:06:35Z'
  authority: generated
  via: create_document
id: task-una-tarea-con-un-history-heredado-que-el-ciclo-actual-no-reconoce-se-puede-cargar-migrar-y-cerrar-po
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

# Una tarea con un history heredado que el ciclo actual no reconoce se puede cargar, migrar y cerrar por CLI

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Nota de tutor_apoe (20261215-180059): una tarea vieja (status ready_for_testing, current_node ritual-closeout, integrada el 2026-08-20) no carga porque TaskDoc rechaza su history: el último ítem 'operator-…-ready-for-testing' no es una transición del ciclo actual. Entonces edit/advance/closeout dicen 'No artifact.task file found' y doctor --repair no la toca; editar desk/ a mano está prohibido. Hacer: deskops desk migrate (o doctor --repair) lleva el history heredado al ciclo actual (o lo conserva como historia no validada) y la tarea queda cargable y cerrable con closeout.

## Scope

_State what is in scope and what is out of scope._

Migración de tareas (deskops/ops/migrations), validación del history en TaskDoc, doctor; tests con un desk sintético.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/ops tests/core

## Done When

_Name the observable condition that makes the task complete._

Test: un desk sintético con una tarea cuyo history termina en una transición vieja; antes no carga, tras desk migrate carga y closeout resolved-by la cierra
