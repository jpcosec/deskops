---
sldb:
  by: agent
  at: '2026-12-18T07:11:54Z'
  authority: generated
  via: save_document_payload
id: task-add-tasks-crea-varias-tareas-desde-un-yaml-en-una-sola-transaccion
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 7a8e855c9
- tests/deskops/test_alta_en_lote.py
- desk/atoms/atom-varias-tareas-se-crean-juntas-con-deskops-add-tasks-todas-o-ninguna.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-supertareas-y-alta-en-lote-campo-parent-en-taskdoc-y-add-task-from-yaml-con-varias-tareas.md@10224e1a30dc7bb803c6236a8339ceee5f950689
---

# add tasks crea varias tareas desde un YAML en una sola transacción

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Una operación add_tasks(from_yaml) lee un YAML cuya raíz es una lista de mapas de campos de tarea (los mismos de add task --from-yaml) y crea todas las tareas en una sola transacción del store: si una falla (validación, dependencia inexistente, id repetido), no queda ninguna creada y ningún ítem del cajón borrado, y el error nombra la posición y el id de la que falló. Una tarea de la lista puede depender de otra de la misma lista. Devuelve la lista de tareas creadas. El campo parent del pedido original no se hace: lo cubren task.aggregate con depends_on e inherits_from.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/operations/flow.py (add_tasks y lo mínimo en add_task para diferir el borrado del ítem del cajón), su registro en interface (CLI deskops add tasks), un test nuevo. No entra: un campo parent, cambios en add task para un solo mapa.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) tests/deskops/test_alta_en_lote.py con un desk temporal: un YAML con una task.aggregate y tres hijas (la aggregate con depends_on a las tres) crea las cuatro; otro YAML igual pero con la tercera hija sin task_type falla con OperationError y no deja ninguna de las cuatro en desk/tasks ni en el índice. 2) implementar add_tasks con un bloque transaction de sldb que envuelve las creaciones. 3) correr la Validation.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_alta_en_lote.py

## Done When

_Name the observable condition that makes the task complete._

El test nuevo pasa.
