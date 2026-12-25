---
sldb:
  by: agent
  at: '2026-12-25T05:45:31Z'
  authority: generated
  via: create_document
id: task-desk-update-registra-las-reglas-propias-del-desk
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on: []
pills: []
files:
- deskops/operations/mantenimiento.py
- tests/deskops/test_reglas_propias_del_desk.py
- docs/workflow-policy-reference.md
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-desk-update-registra-las-reglas-propias-del-desk.md@7732a53b70c3f4a14fc867caf8e055be266c70b7
---

# desk update registra las reglas propias del desk

## Rationale

_Explain why this task exists or the business driver behind it._

Hueco 3 (marca de diseño como condición de activación). Ya se expresa con un RuleDoc del desk que pide un recibo owner (deskops review record --kind owner). Pero el archivo desk/lifecycle/rule-activation-*.md propio queda sin registrar: desk update --apply no lo toma (la doc dice que sí), advance no lo evalúa y doctor dice que todo está sano. La puerta queda abierta en silencio.

## Goal

_Describe the concrete result this task must produce._

desk update lista las reglas desk/lifecycle/rule-*.md sin registrar y desk update --apply las registra como RuleDoc; doctor las avisa.

## Scope

_State what is in scope and what is out of scope._

Entra: reglas en desk/lifecycle, la receta de la marca de diseño en docs/workflow-policy-reference.md y la corrección de su frase sobre reproduction/goldens/owner sin comando. Sale: desk/models, atar la marca al contenido de una declaración, bloquear ediciones.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/operations/mantenimiento.py (desk_update, doctor), solo a través de sldb.api.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops/test_reglas_propias_del_desk.py

## Done When

_Name the observable condition that makes the task complete._

En un desk temporal, una regla propia que pide recibo owner bloquea advance de una task.code tras desk update --apply, y deja de bloquear cuando el recibo se acepta.
