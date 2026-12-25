---
sldb:
  by: agent
  at: '2026-12-25T07:15:20Z'
  authority: generated
  via: save_document_payload
id: task-el-gate-de-tests-acepta-la-carpeta-test-en-singular
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- 'task_returns_to_execution: avance prematuro: falta implementar'
- task_hands_to_testing
- task_hands_to_closeout
references:
- desk/inbox/20261225-023714-suggestion-huecos-de-deskops-para-el-flujo-polylith-antonia-lab-desde-el-acta-25.md
- 2eb73153ac1c7251c341210364103b48146775b6
- tests/deskops/test_gate_de_tests_singular.py
- desk/atoms/atom-el-gate-de-tests-del-closeout-acepta-py-bajo-cualquier-tests-del-repo-o-declarados-en-files.md
depends_on: []
pills: []
files:
- deskops/operations/closeout.py
- tests/deskops/test_gate_de_tests_singular.py
- docs/workflow-policy-reference.md
- desk/atoms/atom-el-gate-de-tests-del-closeout-acepta-py-bajo-cualquier-tests-del-repo-o-declarados-en-files.md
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

closeout verify trata un segmento de ruta llamado exactamente test igual que uno llamado tests en las dos comprobaciones de hoy: en _looks_like_test a cualquier profundidad, y en _tests_from_validation como prefijo (test/), igual que hoy tests/. Se replica el comportamiento del código actual sin añadir ni quitar filtros: no se agrega un filtro por .py ni otras exclusiones, aunque el átomo las describa (esa diferencia no es de esta tarea; anotarla en la entrega). contest/ o testing/ no cuentan.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/operations/closeout.py (_looks_like_test, y _tests_from_validation acepta tokens que empiezan por test/ igual que tests/); en docs/workflow-policy-reference.md la sección "Tests evidence from a suite in another language" (frase "only when it names an existing .py file under a tests/ directory") y la misma regla en el átomo desk/atoms/atom-el-gate-de-tests-del-closeout-acepta-py-bajo-cualquier-tests-del-repo-o-declarados-en-files.md. Sale: ejecutar las pruebas, rutas configurables y cambiar qué extensiones cuentan.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/operations/closeout.py (_looks_like_test, _tests_from_validation).

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops/test_gate_de_tests_singular.py

## Done When

_Name the observable condition that makes the task complete._

El archivo de pruebas nuevo crea un desk temporal (como los fixtures de tests/aceptacion_impl/conftest.py) con test/components/ns/b/reglas.py existente y una tarea task.code que lo cita en references; deskops closeout verify escribe el recibo evidence tests con verdict accepted. También cubre que contest/x.py no cuenta. La doc y el átomo nombran tests/ y test/.
