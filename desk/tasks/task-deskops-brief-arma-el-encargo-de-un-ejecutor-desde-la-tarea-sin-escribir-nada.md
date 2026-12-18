---
sldb:
  by: agent
  at: '2026-12-18T06:58:23Z'
  authority: generated
  via: save_document_payload
id: task-deskops-brief-arma-el-encargo-de-un-ejecutor-desde-la-tarea-sin-escribir-nada
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- b2e96a62b
- tests/deskops/test_brief.py
- desk/atoms/atom-un-coordinador-externo-arma-el-encargo-de-un-ejecutor-con-deskops-brief.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-encargo-generado-por-deskops-dispatch-arma-el-encargo-del-ejecutor-desde-la-tarea.md
---

# deskops brief arma el encargo de un ejecutor desde la tarea, sin escribir nada

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Una operación de solo lectura brief(task, role='') devuelve el texto del encargo de un ejecutor para esa tarea, con el mismo contenido que dispatch prepare pone en prompt.md (la tarea, su contexto de pills, átomos y archivos, y el rol si se pide), pero sin crear carpeta de run, RunDoc ni commit. Agrega una sección Validación que lista solo los comandos de la Validation de la tarea y dice que no se agregan otras pruebas. El CLI es deskops brief <tarea> y el MCP la expone (lectura).

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/operations/despacho.py (reusar _prompt o la parte que arma el texto), su registro en interface y un test nuevo. No entra: cambiar dispatch prepare ni start, el closeout de las micro, test targeted.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) tests/deskops/test_brief.py con un desk temporal (fixture como tests/deskops/test_flujo.py) y una tarea con validation ['npm run build', 'npx vitest run src/pantalla']: brief(task=..., root=...) devuelve un texto que contiene el cuerpo de la tarea, una sección de validación con exactamente esos dos comandos, y git status del repo queda igual antes y después. 2) implementar la operación. 3) correr la Validation.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_brief.py

## Done When

_Name the observable condition that makes the task complete._

El test nuevo pasa y deskops brief <una tarea> --root . imprime el encargo.
