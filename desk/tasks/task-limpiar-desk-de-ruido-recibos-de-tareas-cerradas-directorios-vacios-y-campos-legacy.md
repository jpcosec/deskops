---
sldb:
  by: agent
  at: '2026-12-17T13:09:27Z'
  authority: generated
  via: create_document
id: task-limpiar-desk-de-ruido-recibos-de-tareas-cerradas-directorios-vacios-y-campos-legacy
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
task_type: task.refactor
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/cambio-del-repo/README.md
---

# Limpiar desk/ de ruido: recibos de tareas cerradas, directorios vacíos y campos legacy

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

El desk solo tiene documentos vivos: nada legacy, nada de tareas ya cerradas.

## Scope

_State what is in scope and what is out of scope._

Borrar desk/reviews de tareas que ya no están en desk/tasks; borrar los directorios vacíos de diseños viejos en desk/; quitar de los documentos del desk los campos y modos legacy (legacy-resolved, BoardDoc.tasks, acknowledged_*, ack_reason). No tocar átomos ni materializaciones: esperan a specIR. Cada borrado en un commit con su razón.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- sldb stores check --store .sldb
- deskops doctor --root .

## Done When

_Name the observable condition that makes the task complete._
