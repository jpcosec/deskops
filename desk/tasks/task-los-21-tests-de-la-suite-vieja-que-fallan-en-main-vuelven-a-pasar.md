---
sldb:
  by: agent
  at: '2026-12-14T10:26:12Z'
  authority: generated
  via: create_document
id: task-los-21-tests-de-la-suite-vieja-que-fallan-en-main-vuelven-a-pasar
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

# Los 21 tests de la suite vieja que fallan en main vuelven a pasar

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Los tests de tests/test_*.py que fallan en origin/main (21 al 2026-12-14, lista en la corrida de robocop2) vuelven a pasar: cada falla se clasifica como regresión real (se arregla el código), cambio de comportamiento intencional (se actualiza el test citando el commit que lo cambió) o golden desactualizado (se regenera solo si el cambio es intencional)

## Scope

_State what is in scope and what is out of scope._

Solo los archivos de tests que fallan y el código que una regresión real obligue a tocar; no se mudan tests de capa (eso es la tarea de retirar la suite vieja)

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_*.py

## Done When

_Name the observable condition that makes the task complete._

pytest tests/test_*.py en origin/main sin fallas
