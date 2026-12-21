---
sldb:
  by: agent
  at: '2026-12-21T22:40:19Z'
  authority: generated
  via: save_document_payload
id: task-deskops-sync-informa-el-trabajo-sin-integrar-y-el-estado-de-los-desks-en-todas-las-maquinas
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 266b540b2
- tests/deskops/test_sync.py
- atom-deskops-sync-informa-el-trabajo-sin-integrar-de-todas-las-maquinas-y-no-cambia-nada
- .claude/skills/deskops-workflow/references/deskops-cli.md
depends_on: []
pills: []
files:
- deskops/sync_probe.py
- deskops/operations/sincronia.py
- deskops/operations/interface.py
- tests/deskops/test_sync.py
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms:
- atom-deskops-sync-informa-el-trabajo-sin-integrar-de-todas-las-maquinas-y-no-cambia-nada
- atom-la-sonda-de-deskops-sync-no-depende-del-deskops-instalado-en-la-maquina-remota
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

deskops/sync_probe.py: solo biblioteca estándar y git; se envía por stdin a ssh <host> python3 -. deskops/operations/sincronia.py une máquinas, GitHub y desks. Se registra en deskops/operations/interface.py. Configuración: clave sync de desk/config.local.json con roots, exclude, accounts.<org> (gh_user, email, ssh_alias) y hosts (name, ssh, roots). El PR integrado se localiza en GitHub (gh pr list) por su commit de cabeza. Clasificación: aplicable si basta un paso sin riesgo (avanzar un checkout limpio, cerrar un worktree limpio integrado, borrar una rama integrada); requiere_decision si hay cambios sin commitear, commits solo en esa máquina, PRs abiertos, inbox o tareas integradas sin cerrar; no_revisado si falla o se agota SSH, git o gh; al_dia si no hay causas.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops/test_sync.py tests/deskops/test_superficies.py

## Done When

_Name the observable condition that makes the task complete._

deskops sync responde por las tres máquinas (local, robocop1 y robocop2), reconoce los PRs integrados por su commit de cabeza, marca no_revisado lo que no pudo leer y no modifica ningún repo: no hace fetch en ninguna máquina. Las pruebas cubren cada clasificación y la corrida real queda en el closeout.
