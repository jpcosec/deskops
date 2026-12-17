---
sldb:
  by: agent
  at: '2026-12-17T14:52:50Z'
  authority: generated
  via: create_document
id: task-c7-hooks-al-crear-cambiar-y-borrar-eventos-de-anclaje-oyente-y-jev
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-c4-modelos-en-tres-clases-tipos-declarados-y-borrado-declarado
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/cambio-del-repo/README.md
---

# C7: hooks al crear, cambiar y borrar; eventos de anclaje; oyente y Jev

## Rationale

_Explain why this task exists or the business driver behind it._

Principios 3 y 7 de JP: declarar un tipo declara sus hooks; el anclaje detecta mutaciones y dispara hooks.

## Goal

_Describe the concrete result this task must produce._

Llegar una nota, cambiar un estado o mutar un ancla dispara los hooks del tipo sin que nadie llame advance.

## Scope

_State what is in scope and what is out of scope._

Bloqueada hasta que sldb construya el stream de eventos y los hooks por modelo (nota 9709b63e en su inbox). Jev para los juicios no deterministas.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests/aceptacion

## Done When

_Name the observable condition that makes the task complete._

Una nota nueva en el inbox y un ancla que pasa de intact a changed disparan sus hooks declarados.
