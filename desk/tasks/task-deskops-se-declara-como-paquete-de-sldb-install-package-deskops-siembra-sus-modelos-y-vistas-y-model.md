---
sldb:
  by: agent
  at: '2026-12-13T09:01:44Z'
  authority: generated
  via: create_document
id: task-deskops-se-declara-como-paquete-de-sldb-install-package-deskops-siembra-sus-modelos-y-vistas-y-model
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

# deskops se declara como paquete de sldb: install-package deskops siembra sus modelos y vistas, y MODEL_REFS deja de ser una ruta interna

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

specIR, graph_ui y cualquier consumidor arman un store deskops con sldb stores install-package deskops (PackageDeclaration en el entry point sldb.plugins, igual que specIR desde 7bb7a5a), sin importar rutas internas de deskops. Hoy la fixture de specIR (nota desk/inbox/20261213-060007-suggestion-deskops-expone-de-forma-p-blica-sus-model-refs-y-su-vista-board-o-se-declara-como-paquete-de-sldb.md) importa MODEL_REFS y busca data/views/board.md, y E1 se la rompió.

## Scope

_State what is in scope and what is out of scope._

deskops/core/models/registry.py, el entry point sldb.plugins en pyproject.toml, deskops init sobre install_package, tests de paquete

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- Test nuevo de instalación del paquete en un store sintético
- tests/acceptance y tests/arquitectura en verde

## Done When

_Name the observable condition that makes the task complete._

sldb stores install-package deskops en un store sintético registra los modelos de MODEL_REFS y siembra la vista board; init usa install_package y da el mismo store que hoy; un test de aceptación arma el store solo con install-package
