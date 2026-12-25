---
sldb:
  by: agent
  at: '2026-12-25T05:45:00Z'
  authority: generated
  via: create_document
id: task-el-gate-de-tests-acepta-la-carpeta-test-en-singular
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on: []
pills: []
files:
- deskops/operations/closeout.py
- tests/deskops/test_gate_de_tests_singular.py
- docs/workflow-policy-reference.md
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-el-gate-de-tests-acepta-la-carpeta-test-en-singular.md@7732a53b70c3f4a14fc867caf8e055be266c70b7
---

# El gate de tests acepta la carpeta test en singular

## Rationale

_Explain why this task exists or the business driver behind it._

Hueco 5 (Polylith guarda las pruebas en test/). Verificado: un test_*.py o *_test.py bajo test/ ya cuenta por nombre; falta solo el resto de los .py bajo test/, y la doc dice que solo vale tests/.

## Goal

_Describe the concrete result this task must produce._

closeout verify cuenta como evidencia tests un .py bajo un directorio test/ igual que bajo tests/.

## Scope

_State what is in scope and what is out of scope._

Entra: la detección de archivo de pruebas, la búsqueda en validation y la frase de docs/workflow-policy-reference.md con su átomo. Sale: ejecutar las pruebas y cualquier ruta configurable.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/operations/closeout.py (_looks_like_test, _tests_from_validation).

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops/test_gate_de_tests_singular.py

## Done When

_Name the observable condition that makes the task complete._

Con un desk temporal, una tarea task.code que cita test/components/ns/b/reglas.py obtiene el recibo tests aceptado, y la doc nombra tests/ y test/.
