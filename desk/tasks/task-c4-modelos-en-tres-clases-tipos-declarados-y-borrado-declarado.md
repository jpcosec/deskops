---
sldb:
  by: agent
  at: '2026-12-17T14:52:44Z'
  authority: generated
  via: create_document
id: task-c4-modelos-en-tres-clases-tipos-declarados-y-borrado-declarado
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-c3-el-spec-de-deskops-escrito-como-datos-con-los-modelos-de-specir
- task-r8-corte-a-deskops2-aceptacion-en-verde-renombre-migrate-md-y-borrar-el-paquete-viejo
pills: []
files: []
pointers: []
task_type: task.refactor
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/cambio-del-repo/README.md
---

# C4: modelos en tres clases, tipos declarados y borrado declarado

## Rationale

_Explain why this task exists or the business driver behind it._

Principios 1, 2 y 4 de JP: declaración, ejecución y generados; todo documento de ejecución termina borrado y trazable en git; los tipos se extienden sin Python.

## Goal

_Describe the concrete result this task must produce._

Cada modelo de deskops pertenece a una clase; los tipos de tarea son modelos declarados (create_model, __inherits__); cada documento de ejecución declara cómo termina borrado.

## Scope

_State what is in scope and what is out of scope._

Sobre el paquete ya cortado (R8) y el spec escrito (C3). docs/reconstruccion/codigo.md dice qué modelos se quedan.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests/aceptacion

## Done When

_Name the observable condition that makes the task complete._

Ningún tipo de tarea es una clase Python escrita a mano y todo documento de ejecución tiene su borrado declarado.
