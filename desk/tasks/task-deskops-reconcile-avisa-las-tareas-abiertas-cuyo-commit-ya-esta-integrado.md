---
sldb:
  by: agent
  at: '2026-12-18T09:50:47Z'
  authority: generated
  via: save_document_payload
id: task-deskops-reconcile-avisa-las-tareas-abiertas-cuyo-commit-ya-esta-integrado
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- afd82450b
- tests/deskops/test_reconcile.py
- desk/atoms/atom-deskops-reconcile-y-doctor-avisan-la-tarea-integrada-que-sigue-abierta.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-governance-el-cierre-de-la-tarea-ocurre-dentro-del-pr-y-deskops-reconcile-lo-cruza-con-github.md@10224e1a30dc7bb803c6236a8339ceee5f950689
---

# deskops reconcile avisa las tareas abiertas cuyo commit ya está integrado

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

deskops reconcile --root . lista cada tarea abierta de desk/tasks/ cuyo id aparece como trailer 'Task-Id:' en un commit de la rama de integración (origin/<rama>, por defecto la rama de seguimiento de HEAD, o --branch). Para cada una da el sha y el asunto del commit. doctor muestra el mismo hallazgo como alerta ('N tareas integradas sin cerrar'). Sin red: lee git log local, no gh.

## Scope

_State what is in scope and what is out of scope._

Entra: la operación reconcile (solo lectura) en deskops/operations, su registro en interface, la alerta en el doctor y un test. No entra: cerrar tareas automáticamente, leer PRs de GitHub, documentos de PR.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) operación reconcile(root, branch=None): git log <rama> --format con %(trailers:key=Task-Id,valueonly) y cruce con las tareas abiertas (indexed_documents, modelos de tarea). 2) chequeo de doctor que reusa la función. 3) test en un repo temporal: una tarea con commit integrado aparece; una sin commit no. 4) agregar reconcile a la lista de test_superficies.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_reconcile.py tests/deskops/test_superficies.py

## Done When

_Name the observable condition that makes the task complete._

El test nuevo pasa y deskops reconcile --root . sobre este repo corre.
