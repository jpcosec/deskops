---
sldb:
  by: agent
  at: '2026-12-25T05:45:00Z'
  authority: generated
  via: create_document
id: task-la-ci-de-main-vuelve-a-verde
status: deferred
summary: ''
tags: []
current_node: ''
history: []
references:
- desk/inbox/20261225-023714-suggestion-huecos-de-deskops-para-el-flujo-polylith-antonia-lab-desde-el-acta-25.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# La CI de main vuelve a verde

## Rationale

_Explain why this task exists or the business driver behind it._

Hallado en el triage (2026-12-25): la CI de main falla en ruff format --check (39 archivos) y sus pasos siguientes citan tests/arquitectura y tests/acceptance, que no están versionados. Las pruebas no llegan a correr.

## Goal

_Describe the concrete result this task must produce._

El workflow tests pasa en main.

## Scope

_State what is in scope and what is out of scope._

Entra: formato y las rutas del workflow. Sale: cambios de comportamiento.

## Implementation Path

_Outline the expected implementation route or affected surface._

.github/workflows/tests.yml y ruff format.

## Validation

_List the checks required before this task can close._

- ruff format --check deskops tests
- ruff check deskops tests

## Done When

_Name the observable condition that makes the task complete._

La corrida de GitHub Actions en el PR queda verde.
