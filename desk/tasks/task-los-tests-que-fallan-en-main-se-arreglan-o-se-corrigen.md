---
sldb:
  by: agent
  at: '2026-12-13T19:26:07Z'
  authority: generated
  via: create_document
id: task-los-tests-que-fallan-en-main-se-arreglan-o-se-corrigen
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

# Los tests que fallan en main se arreglan o se corrigen

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Los 7 tests que hoy fallan en main (test_send_wakes_the_target_identity, test_retire_failing_midway_leaves_the_desk_and_store_unchanged, test_cli_help_uses_deskops_name, test_list_tasks_warns_on_malformed_artifact y 3 de test_desk_sync) pasan: cada uno se arregla en el código si detecta un bug, o se corrige el test si quedó desactualizado, con la causa escrita en el commit.

## Scope

_State what is in scope and what is out of scope._

Entra: esos 7 tests y lo mínimo de código que sus causas exijan. No entra: otros tests ni cambios de comportamiento no pedidos por ellos.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/core tests/ops tests/acceptance tests/arquitectura
- python -m pytest -q tests/test_cli.py tests/test_desk_sync.py

## Done When

_Name the observable condition that makes the task complete._

Los 7 pasan en main y la suite por capas tests/core tests/ops tests/acceptance tests/arquitectura queda sin fallas.
