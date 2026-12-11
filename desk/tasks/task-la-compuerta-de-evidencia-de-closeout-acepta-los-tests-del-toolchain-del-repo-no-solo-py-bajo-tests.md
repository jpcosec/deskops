---
sldb:
  by: agent
  at: '2026-12-11T23:05:11Z'
  authority: generated
  via: create_document
id: task-la-compuerta-de-evidencia-de-closeout-acepta-los-tests-del-toolchain-del-repo-no-solo-py-bajo-tests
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

# La compuerta de evidencia de closeout acepta los tests del toolchain del repo, no solo .py bajo tests/

## Rationale

_Explain why this task exists or the business driver behind it._

reference_points_to_test acepta .py y tests TS/JS nuevos (deskops/services/closeout_gates.py:88-105 y :184), pero kimun es Clojure (test/kimun/**/*.cljc, bb test) y ninguna task.code suya puede cerrar con closeout commit ni resolved-by, así que se cierran por supersede mintiendo «el sujeto ya no existe». En MEPU, un .test.tsx fuera de una carpeta tests/ tampoco contaba salvo con recibo del tester, y resolved-by solo acepta --test .py para una task.docs/decision.

## Goal

_Describe the concrete result this task must produce._

La compuerta acepta tests de otros toolchains declarados por el desk (p. ej. *_test.clj[cs] bajo test/, patrón en config) y resolved-by acepta la evidencia de Validation de una task.docs además de un --test.

## Scope

_State what is in scope and what is out of scope._

Entra: TEST_FILE_SUFFIXES y reference_points_to_test en deskops/services/closeout_gates.py, y la evidencia que resolved-by exige según task_type. No entra: la vía de cierre de una task.docs integrada sin preflight (tarea hermana) ni aceptar tests fuera del repo.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/services/closeout_gates.py, deskops/services/closure.py, deskops/config.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_closeout_gates.py tests/test_closeout_test_paths.py tests/test_closeout_resolved_by.py

## Done When

_Name the observable condition that makes the task complete._

Un test con un *_test.cljc bajo test/ cierra una task.code en un desk temporal, y una task.docs se cierra con resolved-by citando su comando de Validation.
