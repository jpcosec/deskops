---
sldb:
  by: agent
  at: '2026-12-24T19:30:00Z'
  authority: generated
  via: create_document
id: task-enrutado-el-tester-excluye-el-vendor-del-executor-aunque-su-request-no-traiga-model
status: deferred
summary: ''
tags: []
current_node: ''
history: []
references:
- desk/drawer/plans/enrutado-de-modelos/README.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms:
- atom-workflow-role-model-routing
---

# Enrutado: el tester excluye el vendor del executor aunque su request.json no traiga model

## Rationale

_Explain why this task exists or the business driver behind it._

Hallado al cerrar la tarea D de enrutado (2026-12-24): el executor de D se despachó antes de existir el router, su request.json no tenía model y el router eligió para el tester el mismo vendor (anthropic) que el executor; el supervisor lo corrigió a mano.

## Goal

_Describe the concrete result this task must produce._

dispatch prepare tester excluye el vendor del executor de la misma tarea también cuando su request.json no trae model, o se niega a elegir y lo dice.

## Scope

_State what is in scope and what is out of scope._

Entra: la búsqueda de excluir_vendor en deskops/operations/despacho.py y sus tests. Sale: la lógica de elegir.

## Implementation Path

_Outline the expected implementation route or affected surface._

Si el request.json del executor no trae model, leer el modelo de started.json (external_ref) o del RunDoc; si no hay ninguna fuente, request["model"] lleva una advertencia explícita de que no se pudo excluir vendor.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/enrutado/test_cableado.py

## Done When

_Name the observable condition that makes the task complete._

Un tester despachado tras un executor sin model en su request no repite su vendor, o la decisión lo advierte.
