---
sldb:
  by: agent
  at: '2026-12-18T11:51:44Z'
  authority: generated
  via: save_document_payload
id: task-levantamiento-de-que-puede-juzgar-jev-en-el-workflow-de-deskops
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 9ba2ed18a
- desk/drawer/plans/jev-en-deskops/README.md
- desk/atoms/atom-jev-filtra-y-propone-en-deskops-no-reemplaza-las-compuertas-ni-decide-por-jp.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.docs
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-governance-levantamiento-de-que-puede-juzgar-jev-typesafe-en-el-workflow-de-deskops.md@10224e1a30dc7bb803c6236a8339ceee5f950689
---

# Levantamiento de qué puede juzgar Jev en el workflow de deskops

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

desk/drawer/plans/jev-en-deskops/README.md lista los puntos del workflow donde hoy juzga una persona, un agente o nadie (triaje del inbox, clase de nota, vínculo PR-tarea, done_when cumplido, camino liviano o completo, riesgo, ambigüedades del preflight, salida y equivalencia de pills), y para cada uno: la pregunta tipada (Choice, Noul o Score con sus criterios), el estado que recibe, de dónde sale en el desk el dato etiquetado para calibrar el umbral y qué pasa en cada tramo (actuar, revisión, persona). Un átomo resume la conclusión. La tolerancia al error queda para JP.

## Scope

_State what is in scope and what is out of scope._

Entra: el documento y el átomo. No entra: llamar a la API de TypeSafe, código, fijar tolerancias.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) primitivas y calibración desde docs.typesafe.ai (choice, noul, score, confidence). 2) puntos de juicio desde deskops/operations (review, mensajes, pr, closeout, cajon) y el historial del desk. 3) documento. 4) átomo.

## Validation

_List the checks required before this task can close._

- test -f desk/drawer/plans/jev-en-deskops/README.md

## Done When

_Name the observable condition that makes the task complete._

Existen el documento y el átomo.
