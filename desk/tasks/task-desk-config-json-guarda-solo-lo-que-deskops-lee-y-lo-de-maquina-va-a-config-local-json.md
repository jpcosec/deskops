---
sldb:
  by: agent
  at: '2026-12-18T07:57:52Z'
  authority: generated
  via: save_document_payload
id: task-desk-config-json-guarda-solo-lo-que-deskops-lee-y-lo-de-maquina-va-a-config-local-json
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- fac052d30
- tests/deskops/test_config_local.py
- desk/atoms/atom-desk-config-json-guarda-solo-lo-que-deskops-lee-lo-de-maquina-va-a-config-local-json.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-las-rutas-y-credenciales-de-maquina-de-dispatch-e-integrate-salen-de-desk-config-json-versionado-a-d.md@10224e1a30dc7bb803c6236a8339ceee5f950689
---

# desk/config.json guarda solo lo que deskops lee y lo de máquina va a config.local.json

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

1) Una operación config_set(key, value, local=True) escribe una clave con puntos (p. ej. dispatch.roles.executor.harness) en desk/config.local.json (o en config.json sin --local), con value leído como JSON si parsea y si no como texto; CLI deskops config set <clave> <valor> [--local]. 2) deskops doctor alerta: cada clave de primer nivel de desk/config.json que deskops no lee (la lista de las que lee es un dato en el código: project_identity, dispatch, heavy_validation, unowned_target, queue_min_available_gb, queue_max_psi_avg60), y cada valor de config.json versionado que sea una ruta absoluta o una URL con credenciales (usuario:clave@). 3) Se quitan integrate, queue_jobs, versions y sandbox de la plantilla deskops/data/templates/config.json, del desk/config.json de este repo y de docs/operator-manual.md.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/operations (config_set y el chequeo de doctor), la plantilla, desk/config.json, docs/operator-manual.md, un test. No entra: los config.json de otros repos (se les avisa), el modo pr de integrate (ya no existe).

## Implementation Path

_Outline the expected implementation route or affected surface._

1) tests/deskops/test_config_local.py: en un desk temporal, config_set('dispatch.roles.executor.harness','claude',local=True) deja la clave anidada en desk/config.local.json y _config la devuelve; un config.json con una clave queue_jobs y un valor '/home/x/y' produce dos alertas del chequeo de doctor; un config.json solo con claves leídas no produce alertas. 2) implementar en un worktree. 3) limpiar plantilla, config del desk y manual. 4) correr la Validation.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_config_local.py

## Done When

_Name the observable condition that makes the task complete._

El test nuevo pasa y deskops doctor --root . no alerta claves sobrantes en el desk de deskops.
