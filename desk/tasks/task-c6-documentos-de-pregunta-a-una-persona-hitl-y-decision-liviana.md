---
sldb:
  by: agent
  at: '2026-12-17T14:52:48Z'
  authority: generated
  via: create_document
id: task-c6-documentos-de-pregunta-a-una-persona-hitl-y-decision-liviana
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

# C6: documentos de pregunta a una persona (HITL) y decisión liviana

## Rationale

_Explain why this task exists or the business driver behind it._

Principio 5 de JP: faltan la pregunta HITL y la decisión liviana (ADR que no va al spec).

## Goal

_Describe the concrete result this task must produce._

Existen los dos tipos de documento de ejecución, con su ciclo y su borrado; lo durable de una decisión liviana pasa a un átomo antes de borrarse.

## Scope

_State what is in scope and what is out of scope._

Tipos declarados sobre C4. Operaciones para crear, responder y cerrar; vistas en la UI.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests/aceptacion

## Done When

_Name the observable condition that makes the task complete._

Una pregunta HITL se crea, se responde y se borra por el CLI, y una decisión liviana se cierra dejando su átomo si corresponde.
