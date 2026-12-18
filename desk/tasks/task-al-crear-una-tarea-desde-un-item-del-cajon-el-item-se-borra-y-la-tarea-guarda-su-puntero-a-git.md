---
sldb:
  by: agent
  at: '2026-12-18T07:05:20Z'
  authority: generated
  via: save_document_payload
id: task-al-crear-una-tarea-desde-un-item-del-cajon-el-item-se-borra-y-la-tarea-guarda-su-puntero-a-git
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 6b0e55687
- tests/deskops/test_origen_en_git.py
- desk/atoms/atom-una-tarea-apunta-a-su-item-de-cajon-por-git-y-el-item-se-borra.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-lo-retirado-se-borra-y-la-tarea-guarda-un-puntero-a-git-para-ver-su-genealogia.md
---

# Al crear una tarea desde un ítem del cajón, el ítem se borra y la tarea guarda su puntero a git

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

add task --from-drawer con un ítem de desk/drawer/tasks/ guarda en from_drawer el valor '<ruta>@<sha>' (sha = el último commit que tiene ese archivo) y borra el archivo del cajón, sin commitear: el commit de la tarea lo lleva. Si el ítem no está commiteado, add task se niega (OperationError), porque el puntero no resolvería. Un from_drawer bajo desk/drawer/plans/ no se borra y se guarda igual, con su @sha. Una operación de lectura origin(task) devuelve {path, commit, text} leyendo el texto con git show <sha>:<ruta>, o text vacío si la tarea no tiene from_drawer.

## Scope

_State what is in scope and what is out of scope._

Entra: add_task en deskops/operations/flow.py, la comparación de from_drawer en deskops/operations/cajon.py (debe aceptar el sufijo @sha), una operación origin nueva y un test. No entra: promote inbox-to-drawer-task (ya borra la nota), los cierres, un campo nuevo en TaskDoc.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) tests/deskops/test_origen_en_git.py: desk temporal con git, un ítem desk/drawer/tasks/task-x.md commiteado; add_task(from_drawer='desk/drawer/tasks/task-x.md', ...) deja from_drawer='desk/drawer/tasks/task-x.md@<sha>', el archivo ya no existe, y origin(task) devuelve el texto original; con un ítem sin commitear, add_task levanta OperationError; con un README bajo desk/drawer/plans/p/ commiteado, el archivo sigue existiendo. 2) implementar. 3) correr la Validation.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_origen_en_git.py

## Done When

_Name the observable condition that makes the task complete._

El test nuevo pasa.
