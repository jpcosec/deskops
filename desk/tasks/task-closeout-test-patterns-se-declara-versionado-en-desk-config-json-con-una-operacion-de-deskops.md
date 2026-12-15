---
sldb:
  by: agent
  at: '2026-12-15T21:06:38Z'
  authority: generated
  via: create_document
id: task-closeout-test-patterns-se-declara-versionado-en-desk-config-json-con-una-operacion-de-deskops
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

# closeout_test_patterns se declara versionado en desk/config.json con una operación de deskops

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Nota de scion (20261214-015937): closeout resolved-by no acepta tests de Go (*_test.go) salvo que el desk declare closeout_test_patterns, pero deskops config set solo escribe desk/config.local.json (de la máquina). Hacer: deskops config set --shared (o el nombre que ya use el CLI para lo versionado) escribe closeout_test_patterns en desk/config.json; config.local.json sigue ganando si existe.

## Scope

_State what is in scope and what is out of scope._

deskops config (operations y CLI), lectura de closeout_test_patterns; tests con desk sintético.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/ops tests/core

## Done When

_Name the observable condition that makes the task complete._

Test: config set --shared closeout_test_patterns '["*_test.go"]' escribe desk/config.json y closeout resolved-by acepta un *_test.go en otro checkout sin config.local.json
