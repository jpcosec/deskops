---
sldb:
  by: agent
  at: '2026-12-15T00:36:23Z'
  authority: generated
  via: create_document
id: task-doctor-deja-de-recetar-sldb-stores-migrate-layout-un-store-viejo-se-reconstruye-con-stores-build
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

# doctor deja de recetar sldb stores migrate-layout: un store viejo se reconstruye con stores build

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

sldb está retirando stores migrate-layout (docs/architecture/primitive-catalog-retiro.md en sldb, 4b43f8ab1). deskops es su único consumidor en código: deskops/ops/migrations/sldb_layout.py:25 (el remedio que imprime doctor) y tests/test_doctor_sldb_layout.py; en prosa, .claude/skills/deskops-workflow/SKILL.md y README.md. Cambiar el remedio a reconstruir el store (sldb stores build) y quitar migrate-layout de la skill y el README.

## Scope

_State what is in scope and what is out of scope._

deskops/ops/migrations/sldb_layout.py, sus tests, la skill y el README.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_doctor_sldb_layout.py

## Done When

_Name the observable condition that makes the task complete._

Ningún archivo versionado de deskops nombra stores migrate-layout y doctor sobre un layout viejo receta stores build
