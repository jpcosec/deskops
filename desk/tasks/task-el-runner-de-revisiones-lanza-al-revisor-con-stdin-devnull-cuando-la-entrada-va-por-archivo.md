---
sldb:
  by: agent
  at: '2026-12-11T23:05:03Z'
  authority: generated
  via: create_document
id: task-el-runner-de-revisiones-lanza-al-revisor-con-stdin-devnull-cuando-la-entrada-va-por-archivo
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
from_drawer: desk/drawer/tasks/task-el-runner-de-revisiones-lanza-al-revisor-con-stdin-devnull-cuando-la-entrada-va-por-archivo.md
---

# El runner de revisiones lanza al revisor con stdin DEVNULL cuando la entrada va por archivo

## Rationale

_Explain why this task exists or the business driver behind it._

El 14-11 varias revisiones de mepu terminaron en technical_failure por timeout de 900s/1800s con salida vacía: deskops/services/review.py:607 llama subprocess.run(argv, input=command["stdin"], …) y cuando la entrega es por archivo command["stdin"] es None, así que el revisor hereda el stdin y pi --print queda esperándolo en segundo plano. El mismo argv a mano responde en 14s.

## Goal

_Describe the concrete result this task must produce._

Cuando command["stdin"] es None, subprocess.run recibe stdin=subprocess.DEVNULL (y no input); cuando hay entrada por stdin, se sigue pasando por input como hoy.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/services/review.py (alrededor de la línea 607) y tests/test_review_command.py. No entra: los timeouts, el engine de review ni el manifest.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/services/review.py, tests/test_review_command.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_review_command.py

## Done When

_Name the observable condition that makes the task complete._

El test test_file_delivery_runs_reviewer_with_stdin_devnull pasa (sin el arreglo se cuelga hasta el timeout corto) y los tests existentes de test_review_command.py siguen verdes.
