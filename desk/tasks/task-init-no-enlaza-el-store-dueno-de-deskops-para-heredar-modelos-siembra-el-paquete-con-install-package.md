---
sldb:
  by: agent
  at: '2026-12-14T02:36:14Z'
  authority: generated
  via: create_document
id: task-init-no-enlaza-el-store-dueno-de-deskops-para-heredar-modelos-siembra-el-paquete-con-install-package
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

# init no enlaza el store dueño de deskops para heredar modelos: siembra el paquete con install_package

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Un store sembrado por deskops init desde un checkout editable no arrastra los documentos del store dueño (sldb, pron) a las vistas que siguen enlaces: los modelos llegan por install_package, como en el caso sin dueño, y no por un enlace al .sldb del checkout.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/ops/bootstrap.py (_deskops_owner_store, _ensure_owner_link, init_local_store) y sus tests. Preferido: usar install_package también con dueño y dejar de crear el enlace. Si algo exige el enlace (p. ej. modelos editados en vivo en el checkout), decirlo y proponer pedirle a sldb un tipo de enlace solo para modelos, sin construirlo. Viene de la nota 20261213-233532-unclear-el-enlace-al-store-due-o-para-importar-modelos-arrastra-sus-documentos-a-los-consumidores (graph_ui).

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/ops tests/acceptance
- python -m pytest -q tests/arquitectura

## Done When

_Name the observable condition that makes the task complete._

Un test con un checkout editable sintético: init no deja enlace al store dueño en store.yaml, los modelos de deskops están registrados, y listar documentos con include_linked no trae documentos de otro store; el board de un desk sembrado así funciona.
