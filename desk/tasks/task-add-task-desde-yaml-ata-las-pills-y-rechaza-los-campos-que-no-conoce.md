---
sldb:
  by: agent
  at: '2026-12-18T12:02:40Z'
  authority: generated
  via: save_document_payload
id: task-add-task-desde-yaml-ata-las-pills-y-rechaza-los-campos-que-no-conoce
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 421dd6505
- tests/deskops/test_add_task_yaml.py
- desk/atoms/atom-un-campo-que-add-task-no-conoce-falla-en-vez-de-descartarse.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# add task desde YAML ata las pills y rechaza los campos que no conoce

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

deskops add task --from-yaml (y el JSON posicional) acepta el campo pills: cada pill se resuelve como en bind pill (debe existir y ser PillDoc) y la tarea queda con esas pills. Un campo del YAML o JSON que no es campo de tarea ni alias (id, evidence, inherit_acceptance_context) falla con 'Task fields not known: <claves>' en vez de descartarse en silencio. Reportado por specIR: sus seis tareas de M4 quedaron con pills: [].

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/operations/flow.py (_merge_source, _TASK_JSON_FIELDS, _TASK_PAYLOAD_DEFAULTS, add_task) y un test. No entra: add tasks por lote más allá de lo que herede de _merge_source.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) pills en los campos y en los defaults. 2) resolver cada pill antes de crear. 3) error con las claves desconocidas. 4) tests: YAML con pills existentes las ata; pill inexistente falla; clave desconocida falla.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_add_task_yaml.py

## Done When

_Name the observable condition that makes the task complete._

Una tarea creada desde un YAML con pills existentes queda con esas pills, y un YAML con una clave desconocida falla nombrándola.
