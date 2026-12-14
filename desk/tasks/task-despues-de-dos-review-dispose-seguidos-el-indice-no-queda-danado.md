---
sldb:
  by: agent
  at: '2026-12-14T21:53:47Z'
  authority: generated
  via: save_document_payload
id: task-despues-de-dos-review-dispose-seguidos-el-indice-no-queda-danado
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
task_type: task.debug
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Después de dos review dispose seguidos el índice no queda dañado

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Nota desk/inbox/20261212-154825 (antonia-lab): tras dos deskops review dispose seguidos, el siguiente advance falla con 'database disk image is malformed'. La recuperación (reconstruir el índice derivado al abrirlo) es de sldb: tarea fb8624eaf en su desk. Aquí queda encontrar qué escritura de review dispose deja el índice dañado (dos conexiones al mismo archivo, un borrado del archivo con una conexión abierta, un residente que sigue escribiendo) y corregirla, con un test dispose → dispose → advance en un desk sintético. No reintentar órdenes en la CLI ni importar internos de sldb (se descartó ember/dispose-index por eso).

## Scope

_State what is in scope and what is out of scope._

deskops (review dispose) y su escritura en sldb; test que repite dispose → dispose → advance.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/ops

## Done When

_Name the observable condition that makes the task complete._

El test de dispose → dispose → advance pasa en un desk sintético sin índice dañado
