---
sldb:
  by: agent
  at: '2026-12-13T22:30:26Z'
  authority: generated
  via: create_document
id: task-los-3-tests-de-aceptacion-y-arquitectura-que-fallan-en-main-pasan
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

# Los 3 tests de aceptación y arquitectura que fallan en main pasan

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Pasan test_global_store_isolation::test_deskops_init_does_not_touch_the_real_global_store, test_kimun_packages::test_deskops_onto_compilation_matches_committed_and_tracks_lost y test_operator_manual_runnable_examples_execute_in_order, que fallan en main. Cada uno se arregla en el código si detecta un bug o se corrige el test si quedó viejo (o se regenera lo generado), con la causa en el commit.

## Scope

_State what is in scope and what is out of scope._

Entra: esos 3 tests y lo mínimo de código o de artefactos generados que exijan. No entra: el repo kimun (congelado, solo lectura) ni otros tests.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/core tests/ops tests/runtime tests/operations tests/acceptance tests/arquitectura

## Done When

_Name the observable condition that makes the task complete._

tests/core tests/ops tests/runtime tests/operations tests/acceptance tests/arquitectura sin fallas.
