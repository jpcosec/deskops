---
sldb:
  by: agent
  at: '2026-12-18T13:22:20Z'
  authority: generated
  via: save_document_payload
id: task-los-artefactos-generados-se-registran-en-el-desk-y-doctor-avisa-los-que-nadie-usa
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- d11ee4085
- tests/deskops/test_artefactos.py
- desk/atoms/atom-un-artefacto-generado-se-registra-con-quien-lo-lee-y-doctor-avisa-el-que-nadie-usa.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-governance-registro-en-el-desk-de-los-artefactos-generados-por-claude-y-por-el-desk.md@10224e1a30dc7bb803c6236a8339ceee5f950689
---

# Los artefactos generados se registran en el desk y doctor avisa los que nadie usa

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

deskops trae ArtifactDoc (desk/artifacts/artifact-*.md): path (ruta del artefacto, o repo-<name>:<ruta>), producer (agent:<id>, human:<id> o el comando), session (tarea, run o encargo; opcional), sources (lista), consumers (lista: tareas, repos, vistas o personas), last_run (ISO 8601; vacío si nunca corrió) y regenerate (comando; opcional). deskops add artifact lo crea. deskops doctor alerta por cada artefacto cuyo archivo no existe, que no tiene consumers o que nunca corrió, con la ruta y el arreglo (borrarlo o declarar quién lo lee). Decisiones 6 y 7 de JP del 19-11; nota de Governance 20261120-194028.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/models/artifact.py, su plantilla, el registro en models y en desk_declaration.yaml, la operación add artifact, el chequeo de doctor, docs/operator-manual.md, MIGRATE.md y un test. No entra: registrar los artefactos de otros repos (cada repo los registra en su desk), borrar artefactos automáticamente.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) modelo y plantilla como PRDoc. 2) add artifact. 3) chequeo en _HEALTH_CHECKS de doctor. 4) manual y MIGRATE. 5) test: artefacto sin consumers y sin last_run da dos alertas; uno completo, ninguna.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_artefactos.py

## Done When

_Name the observable condition that makes the task complete._

deskops add artifact crea el documento y doctor alerta un artefacto sin consumidores, uno que nunca corrió y uno cuyo archivo no existe.
