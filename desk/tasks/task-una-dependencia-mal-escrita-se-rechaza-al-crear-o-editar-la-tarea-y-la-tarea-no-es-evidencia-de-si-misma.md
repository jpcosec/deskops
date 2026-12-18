---
sldb:
  by: agent
  at: '2026-12-18T06:05:35Z'
  authority: generated
  via: save_document_payload
id: task-una-dependencia-mal-escrita-se-rechaza-al-crear-o-editar-la-tarea-y-la-tarea-no-es-evidencia-de-si-misma
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 30b282bd7
- tests/deskops/test_dependencias_y_autorreferencia.py
- desk/atoms/atom-una-dependencia-se-valida-al-escribirla-y-una-ya-podada-cuenta-como-cerrada.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-verificar-y-arreglar-dependencias-inexistentes-n7-y-la-autorreferencia-que-exime-del-gate-de-vinculo.md
---

# Una dependencia mal escrita se rechaza al crear o editar la tarea, y la tarea no es evidencia de sí misma

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

N7: add task y edit task rechazan (OperationError) un depends_on que no resuelve a una tarea del store en ese momento; la regla de activación sigue tratando como cerrada una dependencia que ya no existe, porque el prune borra las tareas cerradas. N11: en closeout verify, una referencia al archivo de la propia tarea (desk/tasks/<id>.md) o a sus recibos (desk/reviews/<id>/...) no cuenta como evidencia de documento.

## Scope

_State what is in scope and what is out of scope._

Entra: add_task y el campo depends_on de edit en deskops/operations/flow.py, _found_documents en deskops/operations/closeout.py y un test nuevo. No entra: la regla de activación (sldb evalúa all() como verdadero sobre vacío y así debe quedar), otras evidencias.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) tests/deskops/test_dependencias_y_autorreferencia.py con el fixture desk de tests/deskops/test_flujo.py: add_task con depends_on=['task-no-existe'] levanta OperationError; con una tarea existente pasa; edit de depends_on a un id inexistente levanta OperationError; una tarea task.docs con references=['desk/tasks/<su id>.md'] no tiene 'document' en found de closeout verify. 2) implementar en flow.py y closeout.py. 3) correr la Validation.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_dependencias_y_autorreferencia.py

## Done When

_Name the observable condition that makes the task complete._

El test nuevo pasa.
