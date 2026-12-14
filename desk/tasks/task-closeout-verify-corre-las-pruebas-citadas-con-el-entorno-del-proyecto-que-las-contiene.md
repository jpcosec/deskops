---
sldb:
  by: agent
  at: '2026-12-14T20:48:05Z'
  authority: generated
  via: create_document
id: task-closeout-verify-corre-las-pruebas-citadas-con-el-entorno-del-proyecto-que-las-contiene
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

# closeout verify corre las pruebas citadas con el entorno del proyecto que las contiene

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Notas desk/inbox/20261213-140724 y desk/inbox/20261213-142453 (antonia-lab): closeout verify corre cada prueba citada con el Python del uv tool de deskops; una prueba que necesita dependencias del proyecto (hypothesis, el propio paquete) sale tests_failed, y el 13-12 el tool quedó sin pytest. Que use el entorno del proyecto que contiene la prueba (uv run --project <pyproject más cercano> pytest …).

## Scope

_State what is in scope and what is out of scope._

deskops (closeout verify), test con un repo sintético con un subproyecto uv que declara una dependencia de desarrollo.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/ops

## Done When

_Name the observable condition that makes the task complete._

closeout verify pasa una prueba que importa una dependencia solo declarada en el subproyecto
