---
sldb:
  by: agent
  at: '2026-12-25T05:45:00Z'
  authority: generated
  via: create_document
id: task-la-receta-de-tipo-de-tarea-propio-de-docs-configuration-md-vuelve-a-funcionar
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

# La receta de tipo de tarea propio de configuration.md vuelve a funcionar

## Rationale

_Explain why this task exists or the business driver behind it._

Hallado en el triage: la receta importa deskops.core.models (no existe), desk update --apply no carga desk/models y el test que la cubría (tests/test_docs_recipes.py) no existe. add task la rechaza con task.runbook is not a registered task type. La necesitará un desk que quiera un tipo Polylith propio.

Respuesta de la sesión de diseño (25-12, diseno/concilio/entradas/diseno-respuesta-a-deskops.md y acta-26). La marca de diseño no necesita un tipo de tarea nuevo, así que esto puede seguir en el drawer. No se abre trabajo hasta el piloto en el repo real.

## Goal

_Describe the concrete result this task must produce._

La receta corre de punta a punta en un desk temporal.

## Scope

_State what is in scope and what is out of scope._

Entra: el registro de desk/models o la corrección de la doc, y su test. Sale: tipos nuevos de fábrica.

## Implementation Path

_Outline the expected implementation route or affected surface._

docs/configuration.md y deskops/operations/mantenimiento.py.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops/test_receta_de_tipo_propio.py

## Done When

_Name the observable condition that makes the task complete._

El test de la receta pasa.
