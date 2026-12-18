---
sldb:
  by: agent
  at: '2026-12-18T06:51:00Z'
  authority: generated
  via: save_document_payload
id: task-un-cierre-no-borra-una-tarea-de-la-que-heredan-otras-tareas-abiertas
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 14d5f7940
- tests/deskops/test_cierre_con_herederas.py
- desk/atoms/atom-una-tarea-de-la-que-otras-heredan-no-se-cierra-hasta-soltarlas.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-governance-closeout-no-borra-una-tarea-de-la-que-otras-heredan-inherits-from-o-las-herederas-siguen.md
---

# Un cierre no borra una tarea de la que heredan otras tareas abiertas

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Todo cierre que borra la tarea (closeout commit, supersede, retire, resolved-by) se niega con OperationError si otra tarea del store tiene a la que se cierra en su inherits_from; el mensaje nombra a las herederas y sugiere quitarles el vínculo con deskops edit task <heredera> inherits_from. Sin herederas, el cierre sigue igual que hoy.

## Scope

_State what is in scope and what is out of scope._

Entra: _delete_for_close en deskops/operations/closeout.py (por donde pasan todos los cierres) y un test nuevo. No entra: list tasks, la composición de campos heredados de sldb, depends_on.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) tests/deskops/test_cierre_con_herederas.py con un desk temporal (fixture como tests/deskops/test_dependencias_y_autorreferencia.py): task-madre y task-hija con inherits_from ['task-madre']; _delete_for_close sobre la madre levanta OperationError que menciona task-hija y no borra desk/tasks/task-madre.md; después de quitar inherits_from de la hija, el borrado pasa. 2) en _delete_for_close, antes de borrar, buscar entre los documentos del store cuyo modelo es tarea los que tienen el id en inherits_from. 3) correr la Validation.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_cierre_con_herederas.py

## Done When

_Name the observable condition that makes the task complete._

El test nuevo pasa.
