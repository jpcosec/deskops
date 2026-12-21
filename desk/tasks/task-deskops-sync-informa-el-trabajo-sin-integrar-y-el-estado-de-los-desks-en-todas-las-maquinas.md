---
sldb:
  by: agent
  at: '2026-12-21T22:21:46Z'
  authority: generated
  via: create_document
id: task-deskops-sync-informa-el-trabajo-sin-integrar-y-el-estado-de-los-desks-en-todas-las-maquinas
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on: []
pills: []
files:
- deskops/sync_probe.py
- deskops/operations/sincronia.py
- tests/deskops/test_sync.py
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-governance-puesta-al-dia-de-los-clones-base-de-la-maquina-coordinadora-y-doctor-que-valida-cada-tare.md@10224e1a30dc7bb803c6236a8339ceee5f950689
---

# deskops sync informa el trabajo sin integrar y el estado de los desks en todas las máquinas

## Rationale

_Explain why this task exists or the business driver behind it._

Pedido de Governance 20261121-040358 y de JP 2026-12-21: saber qué desks, repos y worktrees están al día exige hoy varias pasadas a mano, repo por repo y máquina por máquina.

## Goal

_Describe the concrete result this task must produce._

deskops sync recorre los repos de las carpetas configuradas, en esta máquina y en las remotas por SSH, y clasifica cada uno en al_dia, aplicable, requiere_decision o no_revisado, con la causa.

## Scope

_State what is in scope and what is out of scope._

Entra: sonda de solo lectura, operación sync, configuración local, pruebas y referencia del CLI. No entra: aplicar cambios, juicios con Jev, campos nuevos en RepositoryDoc ni validar cada tarea en doctor.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/sync_probe.py (solo biblioteca estándar y git, se envía por stdin a ssh python3), deskops/operations/sincronia.py (une máquinas, GitHub y desks), registro en operations/interface.py.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops/test_sync.py tests/deskops/test_superficies.py

## Done When

_Name the observable condition that makes the task complete._

deskops sync informa las tres máquinas, compara contra el commit del PR integrado, marca no_revisado lo que no pudo leer y no modifica ningún repo salvo las referencias remotas del fetch local.
