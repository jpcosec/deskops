---
sldb:
  by: agent
  at: '2026-12-24T19:30:00Z'
  authority: generated
  via: create_document
id: task-enrutado-route-explain-y-route-accounts-tambien-como-herramientas-mcp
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

# Enrutado: route explain y route accounts también como herramientas MCP

## Rationale

_Explain why this task exists or the business driver behind it._

Hallado en la tarea D de enrutado (2026-12-24): las operaciones quedaron solo en la CLI porque tests/deskops/test_superficies.py fija la lista exacta de herramientas MCP y la tarea no podía cambiar tests existentes.

## Goal

_Describe the concrete result this task must produce._

route_explain y route_accounts aparecen en la superficie MCP de deskops.

## Scope

_State what is in scope and what is out of scope._

Entra: el decorador de deskops/operations/enrutado.py y la lista esperada de test_superficies.py. Sale: el comportamiento de las operaciones.

## Implementation Path

_Outline the expected implementation route or affected surface._

Cambiar surfaces a ("cli", "mcp") y actualizar la lista de herramientas esperadas en test_superficies.py.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops/test_superficies.py tests/enrutado

## Done When

_Name the observable condition that makes the task complete._

Un cliente MCP de deskops lista route_explain y route_accounts.
