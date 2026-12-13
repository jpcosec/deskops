---
sldb:
  by: agent
  at: '2026-12-13T21:56:03Z'
  authority: generated
  via: create_document
id: task-la-suite-por-capas-queda-en-verde-los-4-tests-que-fallaban-en-main-y-ahora-viven-en-capas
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

# La suite por capas queda en verde: los 4 tests que fallaban en main y ahora viven en capas

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Pasan los 4 tests que fallan en main y que la mudanza dejó en la suite por capas: tests/ops/test_gitignore_policy.py (exige .sldb/core en git; JP lo sacó de git el 2026-12-07), tests/core/test_composition.py::test_task_doc_keeps_machine_metadata_in_frontmatter y los dos de tests/core/test_graph_extract_sources.py (un target declarado excluido produce nodo). Cada uno se arregla en el código si detecta un bug o se corrige el test si quedó viejo, con la causa en el commit.

## Scope

_State what is in scope and what is out of scope._

Entra: esos 4 tests y lo mínimo de código que exijan. No entra: otros tests ni cambios de comportamiento no pedidos por ellos.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/core tests/ops tests/runtime tests/operations tests/acceptance tests/arquitectura

## Done When

_Name the observable condition that makes the task complete._

tests/core tests/ops tests/runtime tests/operations tests/acceptance tests/arquitectura sin fallas.
