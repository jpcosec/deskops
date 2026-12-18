---
sldb:
  by: agent
  at: '2026-12-18T11:56:49Z'
  authority: generated
  via: create_document
id: task-deskops-flow-usa-activity-from-edges-de-specir-y-borra-su-copia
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
---

# deskops flow usa activity_from_edges de specIR y borra su copia

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

deskops/operations/flujo.py arma el activity del ciclo de vida con specir.visual.activity_from_edges (M4g de specIR, bba34a38): step_label 'Ritual <nombre>', terminal_step que agrupa los terminales en 'cerrada' (status closed) y 'fuera' (el resto), partition 'Ciclo de vida'; agrega las notas de activación sobre el dict y renderiza con render_to_file pasando el dict, sin tempfile ni YAML. Se borran _spec y _label. deskops flow devuelve los mismos ids Task_<ritual> que hoy.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/operations/flujo.py y tests/deskops/test_flujo.py. No entra: cambios en specIR.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) reemplazar _spec por activity_from_edges + notas. 2) render_to_file con el dict. 3) correr test_flujo.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_flujo.py

## Done When

_Name the observable condition that makes the task complete._

flujo.py no tiene _spec ni _label y test_flujo pasa.
