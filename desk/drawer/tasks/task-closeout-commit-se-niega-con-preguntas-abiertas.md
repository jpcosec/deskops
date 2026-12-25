---
sldb:
  by: agent
  at: '2026-12-25T05:45:00Z'
  authority: generated
  via: create_document
id: task-closeout-commit-se-niega-con-preguntas-abiertas
status: deferred
summary: ''
tags: []
current_node: ''
history: []
references:
- desk/inbox/20261225-023714-suggestion-huecos-de-deskops-para-el-flujo-polylith-antonia-lab-desde-el-acta-25.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# closeout commit se niega con preguntas abiertas

## Rationale

_Explain why this task exists or the business driver behind it._

Huecos 1 y 2 (entrega retenida con preguntas). deskops ask ya deja la pregunta ligada a la tarea, pero closeout commit cierra y borra la tarea con la pregunta sin responder, y queda huérfana. El patrón dice que quien implementa puede preguntar y dejar la parte pendiente.

## Goal

_Describe the concrete result this task must produce._

closeout commit no cierra una tarea con preguntas abiertas y nombra cada una.

## Scope

_State what is in scope and what is out of scope._

Entra: closeout commit. Sale: supersede, resolved-by y retire (la tarea desaparece por otra vía y no cambian); advance, que sigue sin frenar el trabajo; la absorción parcial.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/operations/closeout.py (closeout_commit), leyendo QuestionDoc con status open de la tarea.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops/test_cierre_con_preguntas.py

## Done When

_Name the observable condition that makes the task complete._

En un desk temporal, closeout commit de una tarea con una pregunta abierta falla nombrándola sin crear commit, y cierra después de deskops answer.
