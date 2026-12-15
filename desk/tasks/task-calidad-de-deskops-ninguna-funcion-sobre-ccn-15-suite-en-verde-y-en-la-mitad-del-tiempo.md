---
sldb:
  by: agent
  at: '2026-12-15T01:37:23Z'
  authority: generated
  via: create_document
id: task-calidad-de-deskops-ninguna-funcion-sobre-ccn-15-suite-en-verde-y-en-la-mitad-del-tiempo
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-deskops-va-solo-por-sldb-api-sin-imports-internos-de-sldb-sin-yaml-propio-y-sin-sldb-cache
pills: []
files: []
pointers: []
task_type: task.refactor
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Calidad de deskops: ninguna función sobre CCN 15, suite en verde y en la mitad del tiempo

## Rationale

_Explain why this task exists or the business driver behind it._

JP 2026-12-14: antes de UI/MCP deskops tiene que estar suficientemente bien. Medido: 85 funciones sobre CCN 15, 52 noqa C901, MI C en core/closure.py, core/review.py, core/doc_access.py, core/atoms.py y surfaces/cli/commands/view.py; 6 tests ya fallan en main (e2e_agent, materialization_targets_outside_package); la suite tarda 35 min por 42 git init, 9 copias de _make_repo y subprocess.

## Goal

_Describe the concrete result this task must produce._

lizard -C 15 -w deskops sin avisos y sin noqa C901; suite completa en verde; tiempo de la suite al menos a la mitad, medido antes y después.

## Scope

_State what is in scope and what is out of scope._

Entra: partir funciones complejas por responsabilidad (empezando por los archivos MI C); arreglar los 6 tests rojos de main; un solo _make_repo en tests/closeout_desk.py, tests sobre la plantilla de sesión (_lifecycle_desk_template) y en proceso en vez de subprocess; revisar el doble pase warm/cold del fixture sldb_cache. Sale: cambios de comportamiento, UI/MCP.

## Implementation Path

_Outline the expected implementation route or affected surface._

Medir con --durations=30 y lizard; tests rojos primero; luego velocidad de la suite; luego complejidad archivo por archivo, midiendo después de cada uno.

## Validation

_List the checks required before this task can close._

- lizard -C 15 -w deskops
- python -m pytest tests -q -n 4

## Done When

_Name the observable condition that makes the task complete._

lizard sin avisos, 0 noqa C901, suite completa en verde, tiempo antes/después registrado en el commit.
