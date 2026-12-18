---
sldb:
  by: agent
  at: '2026-12-18T12:05:44Z'
  authority: generated
  via: create_document
id: task-flow-deja-de-normalizar-ids-y-de-fijar-el-inicio-a-mano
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
task_type: task.refactor
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# flow deja de normalizar ids y de fijar el inicio a mano

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

deskops/operations/flujo.py pasa las aristas tal cual a activity_from_edges y le da start=ENTRY_NODE (specIR b4f13261 normaliza direcciones y acepta start). Se borran la lista 'named' con name_of y el reemplazo de data.start. Los ids BPMN no cambian.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/operations/flujo.py. No entra: el test (ya comprueba los ids y el StartEvent).

## Implementation Path

_Outline the expected implementation route or affected surface._

1) quitar named y el if ENTRY_NODE. 2) start=ENTRY_NODE. 3) test_flujo.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_flujo.py

## Done When

_Name the observable condition that makes the task complete._

flujo.py no llama a name_of y test_flujo pasa.
