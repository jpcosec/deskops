---
sldb:
  by: agent
  at: '2026-12-18T06:11:09Z'
  authority: generated
  via: save_document_payload
id: task-doctor-avisa-cuando-una-tarea-hija-repite-el-done-when-o-la-validation-de-su-aggregate
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 272ff1c5d
- tests/deskops/test_criterio_heredado.py
- desk/atoms/atom-el-criterio-de-un-aggregate-no-se-copia-a-sus-hijas-y-doctor-avisa-si-pasa.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-sin-herencia-de-criterio-doctor-avisa-si-una-hija-repite-el-done-when-o-la-validation-de-su-aggregate.md
---

# doctor avisa cuando una tarea hija repite el Done When o la Validation de su aggregate

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

deskops doctor agrega una alerta (no un error) por cada tarea que hereda (inherits_from) de una tarea task.aggregate y cuyo done_when es igual al del aggregate, o cuya validation comparte al menos un comando con la del aggregate. La alerta nombra la hija, el aggregate y qué repite. Una hija con criterio propio no genera alerta.

## Scope

_State what is in scope and what is out of scope._

Entra: un chequeo nuevo en la lista de chequeos de salud de deskops/operations/mantenimiento.py y un test nuevo. No entra: cambiar inherit_acceptance_context, add task, ni que doctor falle por esto.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) tests/deskops/test_criterio_heredado.py con el fixture desk de tests/deskops/test_flujo.py: crear un TaskAggregateDoc task-macro (task_type task.aggregate, done_when 'La macro pasa F2', validation ['npm run e2e']), una TaskDocsDoc task-micro-copia con inherits_from ['task-macro'] y la misma validation, y una task-micro-propia con inherits_from ['task-macro'] y validation propia. doctor(root=...)['alerts'] menciona task-micro-copia y no task-micro-propia. 2) implementar el chequeo comparando done_when con strip() y validation como conjuntos de strings con strip(). 3) correr la Validation.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_criterio_heredado.py

## Done When

_Name the observable condition that makes the task complete._

El test nuevo pasa.
