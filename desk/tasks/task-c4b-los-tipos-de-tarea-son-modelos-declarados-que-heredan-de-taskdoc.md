---
sldb:
  by: agent
  at: '2026-12-18T02:20:12Z'
  authority: generated
  via: create_document
id: task-c4b-los-tipos-de-tarea-son-modelos-declarados-que-heredan-de-taskdoc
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
from_drawer: desk/drawer/plans/cambio-del-repo/README.md
---

# C4b: los tipos de tarea son modelos declarados que heredan de TaskDoc

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Los siete tipos de tarea (task.code, task.docs, task.debug, task.refactor, task.decision, task.external, task.aggregate) dejan de ser clases Python en deskops/models/task_types.py y pasan a ser declaraciones de modelo con base TaskDoc, de modo que un desk agregue un tipo nuevo (por ejemplo una tarea de UI con campos extra) declarándolo, sin escribir Python.

## Scope

_State what is in scope and what is out of scope._

Depende de la respuesta de sldb a la nota 20261217-231704 (cómo un paquete declara un modelo como dato). Dentro: task_types.py, el registro de modelos, las reglas de activación y cierre que nombran los modelos por tipo, y un test que declara un tipo nuevo con un campo extra. Fuera: hooks por tipo (C7).

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests

## Done When

_Name the observable condition that makes the task complete._

deskops/models no tiene clases por tipo de tarea; sldb models list --store .sldb muestra los siete tipos; un test declara task.ui con un campo extra y crea una tarea de ese tipo
