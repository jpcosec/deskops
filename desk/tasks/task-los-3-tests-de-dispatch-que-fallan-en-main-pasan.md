---
sldb:
  by: agent
  at: '2026-12-14T00:00:37Z'
  authority: generated
  via: create_document
id: task-los-3-tests-de-dispatch-que-fallan-en-main-pasan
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
task_type: task.debug
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Los 3 tests de dispatch que fallan en main pasan

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Pasan los 3 tests que fallan en main y que la mudanza dejó en la suite por capas: tests/operations/test_dispatch.py::test_start_commits_the_rundoc..., tests/operations/test_dispatch.py::test_start_commits_the_run_md... y tests/runtime/test_dispatch_paseo.py::test_config_requires_the_fields_of_its_runtime. Cada uno se arregla en el código si detecta un bug o se corrige el test si quedó viejo, con la causa en el commit.

## Scope

_State what is in scope and what is out of scope._

Entra: esos 3 tests y lo mínimo de código que exijan. No entra: otros tests ni cambios de comportamiento no pedidos por ellos.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/core tests/ops tests/runtime tests/operations tests/acceptance tests/arquitectura

## Done When

_Name the observable condition that makes the task complete._

tests/core tests/ops tests/runtime tests/operations tests/acceptance tests/arquitectura sin fallas.
