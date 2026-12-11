---
sldb:
  by: agent
  at: '2026-12-11T23:05:04Z'
  authority: generated
  via: create_document
id: task-las-rutas-y-credenciales-de-maquina-de-dispatch-e-integrate-salen-de-desk-config-json-a-config-local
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
from_drawer: desk/drawer/tasks/task-las-rutas-y-credenciales-de-maquina-de-dispatch-e-integrate-salen-de-desk-config-json-versionado-a-d.md
---

# Las rutas y credenciales de máquina de dispatch e integrate salen de desk/config.json a config.local.json

## Rationale

_Explain why this task exists or the business driver behind it._

El concilio (2026-11-22) pidió sacar de desk/config.json versionadas las rutas de una máquina (/mnt/ssd/…, /home/robocop/.scion/…) y el credential.helper con la cuenta de una persona, en los desks de deskops y sldb. El mecanismo ya existe: DeskConfig.load mezcla config.local.json (no versionado, en .gitignore) sobre config.json con deep merge (deskops/config.py, DeskConfig), y queue/dispatch/integrate leen por ahí.

## Goal

_Describe the concrete result this task must produce._

Un comando de deskops escribe una clave en config.local.json validando con DeskConfig (p. ej. `deskops config set --local <ruta.de.clave> <valor> --root .`); en deskops (y sldb por su coordinador) las claves de máquina de dispatch e integrate pasan a config.local.json y config.json queda con lo versionable (branch, mode, remote_url sin credenciales, timeouts, retry_exit_codes); doctor avisa si el config.json versionado contiene rutas absolutas o un credential.helper.

## Scope

_State what is in scope and what is out of scope._

Entra: el comando nuevo, el aviso de doctor, tests y docs, y aplicarlo en el desk de deskops. No entra: el modo pr de integrate (tarea hermana) ni aplicar en sldb desde aquí.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/config.py, deskops/cli/commands/doctor.py, deskops/queue.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_queue_cli.py tests/test_doctor_absolute_paths.py

## Done When

_Name the observable condition that makes the task complete._

Un test escribe una clave anidada en config.local.json de un desk temporal y DeskConfig.load la toma por encima de config.json; doctor avisa ante una ruta absoluta en config.json; `deskops queue list` sigue andando tras aplicar en deskops.
