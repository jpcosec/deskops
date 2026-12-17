---
sldb:
  by: agent
  at: '2026-12-17T14:52:46Z'
  authority: generated
  via: create_document
id: task-c5-el-conocimiento-pasa-a-specir-repo-por-repo
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-c4-modelos-en-tres-clases-tipos-declarados-y-borrado-declarado
pills: []
files: []
pointers: []
task_type: task.refactor
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/cambio-del-repo/README.md
---

# C5: el conocimiento pasa a specIR, repo por repo

## Rationale

_Explain why this task exists or the business driver behind it._

Decisión de JP 2026-12-16: specIR es dueño de átomos, ADR, crossroads, specs y materializaciones; deskops queda como workflow.

## Goal

_Describe the concrete result this task must produce._

Los modelos de conocimiento viven en specIR; los stores consumidores migran con alias temporales que se borran al final.

## Scope

_State what is in scope and what is out of scope._

Según docs/reconstruccion/a-specir.md. Bloqueada hasta que specIR declare sus modelos. Los 98 átomos que describen código no se migran. MIGRATE.md por repo.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests/aceptacion
- sldb stores check --store .sldb

## Done When

_Name the observable condition that makes the task complete._

deskops no define modelos de conocimiento y los cinco stores consumidores están migrados y sin alias.
