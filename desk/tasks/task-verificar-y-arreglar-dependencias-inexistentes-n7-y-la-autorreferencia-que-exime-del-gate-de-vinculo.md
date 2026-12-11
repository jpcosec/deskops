---
sldb:
  by: agent
  at: '2026-12-11T23:05:06Z'
  authority: generated
  via: create_document
id: task-verificar-y-arreglar-dependencias-inexistentes-n7-y-la-autorreferencia-que-exime-del-gate-de-vinculo
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-escenarios-del-workflow-escritos-para-fallar-hoy-cerrar-desde-ejecucion-con-tests-rojos-fuera-del-bo
pills: []
files: []
pointers: []
task_type: task.debug
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-verificar-y-arreglar-dependencias-inexistentes-n7-y-la-autorreferencia-que-exime-del-gate-de-vinculo.md
---

# Verificar y arreglar dependencias inexistentes (N7) y la autorreferencia que exime del gate de vínculos (N11)

## Rationale

_Explain why this task exists or the business driver behind it._

Sale del diagnóstico de deskops del 25-11 (desk/drawer/plans/deskops-plugin-de-sldb/diagnostico.md), ordenado en capas núcleo, operación y uso: una dependencia inexistente podría satisfacer `all(depends_on: status = closed)` vacíamente, y una referencia a la propia tarea podría eximir del gate de vínculos.

## Goal

_Describe the concrete result this task must produce._

Dos escenarios que demuestran o descartan N7 y N11, y el arreglo de lo que se confirme.

## Scope

_State what is in scope and what is out of scope._

Entra: los dos escenarios y sus arreglos en el núcleo de deskops. No entra: otras reglas del diagnóstico.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/services/tasks.py, deskops/services/closeout_gates.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_cli.py tests/test_closeout_gates.py

## Done When

_Name the observable condition that makes the task complete._

Los dos escenarios pasan como tests: una dependencia inexistente no satisface el gate y una autorreferencia no lo exime (o queda evidencia de que ya era así).
