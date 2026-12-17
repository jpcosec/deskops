---
sldb:
  by: agent
  at: '2026-12-17T14:52:52Z'
  authority: generated
  via: create_document
id: task-c8-la-ui-arma-sus-pantallas-desde-los-tipos-declarados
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
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/cambio-del-repo/README.md
---

# C8: la UI arma sus pantallas desde los tipos declarados

## Rationale

_Explain why this task exists or the business driver behind it._

Con tipos como datos, la UI no debería tener formularios ni pantallas escritos a mano por tipo.

## Goal

_Describe the concrete result this task must produce._

Un tipo nuevo declarado aparece en la UI con su formulario y su vista sin tocar código de la UI.

## Scope

_State what is in scope and what is out of scope._

ui/ y deskops2/surfaces/http.py, sobre plantillas Astryx.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- cd ui && npm test

## Done When

_Name the observable condition that makes the task complete._

Declarar un tipo de tarea nuevo lo muestra en Board y Tarea sin cambios en ui/.
