---
sldb:
  by: agent
  at: '2026-12-14T15:00:30Z'
  authority: generated
  via: create_document
id: task-desk-update-apply-no-falla-cuando-el-indice-sigue-documentos-borrados-en-git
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

# desk update --apply no falla cuando el índice sigue documentos borrados en git

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Con documentos trackeados que ya no existen (notas del inbox borradas en git), 'deskops desk update --apply' deja de seguirlos antes de actualizar el contrato del modelo, en vez de salir 1 con FileNotFoundError en 'Updating the <Model> contract...'; después doctor no reporta 'Tracked document is gone' por ellos. Nota del inbox 20261214-114917-alert-desk-update-apply-falla-si-el-indice-sigue-un-inbox-borrado-en-git (antonia-lab).

## Scope

_State what is in scope and what is out of scope._

El orden de desk update --apply en deskops (o, si la re-extracción del contrato está en sldb y falla con documentos ausentes, una nota a sldb con la reproducción). Test que falle sin el arreglo, con un desk sintético: init, notas trackeadas, borrarlas del disco, provocar la actualización del contrato.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/ops

## Done When

_Name the observable condition that makes the task complete._

El test pasa y dos corridas seguidas de desk update --apply sobre el desk sintético salen 0
