---
sldb:
  by: agent
  at: '2026-12-18T11:19:14Z'
  authority: generated
  via: save_document_payload
id: task-el-cierre-de-una-tarea-va-dentro-de-su-pr-y-pr-check-lo-comprueba
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 7a9e2fc64
- tests/deskops/test_pr_check.py
- desk/atoms/atom-el-cierre-de-una-tarea-viaja-en-su-pr-y-pr-check-base-lo-exige.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# El cierre de una tarea va dentro de su PR y pr check lo comprueba

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

deskops pr check --pr N --base <rama> además comprueba, en git log <base>..HEAD, que cada origin 'task-…' del documento que el PR borra de desk/tasks lo borra un commit de cierre del mismo PR (trailers Task-Id: <id> y Closeout-Mode); una tarea que el PR no borra queda abierta y el PR solo la avanza. Sin --base el check es el de hoy. El manual y la skill dicen que el cierre se hace en la rama del PR con deskops closeout commit antes de integrar.

## Scope

_State what is in scope and what is out of scope._

Entra: la comprobación con --base en deskops/operations/pr.py, su test, y una sección en docs/operator-manual.md y en .claude/skills/deskops-workflow/SKILL.md. No entra: cambiar closeout commit, leer GitHub, el CI de los consumidores.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) pr_check(pr, base=None): si base, git diff --name-only --diff-filter=D <base>...HEAD -- desk/tasks/ da las tareas borradas; para cada origin task- borrada, git log <base>..HEAD --format=%(trailers:key=Task-Id,valueonly) %(trailers:key=Closeout-Mode,valueonly) debe tener ese id con un modo; si falta, error. 2) test en repo temporal: rama que cierra con closeout commit pasa; rama que borra la tarea a mano falla; rama que solo avanza pasa. 3) docs.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_pr_check.py tests/deskops/test_docs_nombran_comandos_vivos.py

## Done When

_Name the observable condition that makes the task complete._

Los tests pasan.
