---
sldb:
  by: agent
  at: '2026-12-18T07:29:20Z'
  authority: generated
  via: save_document_payload
id: task-una-pill-declara-el-trabajo-al-que-pertenece-y-como-termina
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 67932a075
- tests/deskops/test_pill_trabajo.py
- desk/atoms/atom-una-pill-nace-con-el-trabajo-al-que-pertenece-y-como-termina.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-una-pill-declara-el-trabajo-al-que-pertenece-y-como-termina-y-deskops-avisa-de-la-que-quedo-sin-trab.md@b65f879dbc8fab82489d00befab19bf0b2d327f8
---

# Una pill declara el trabajo al que pertenece y cómo termina

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

PillDoc gana dos campos opcionales: work (id de una tarea o ruta de un plan del cajón) y exit (code, atom o delete). deskops add pill exige --work y --exit para una pill nueva y rechaza un work que no es una tarea del store ni un archivo bajo desk/drawer/plans/. closeout verify de una tarea agrega un aviso (no bloquea) por cada pill cuyo work es esa tarea, con su exit. deskops doctor emite una alerta por cada pill con work que ya no existe (huérfana). Las pills existentes sin work se siguen leyendo; doctor las cuenta en una sola línea.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/models/pill.py (dos campos opcionales), add_pill en deskops/operations/flow.py, closeout_verify, un chequeo en mantenimiento.py, un test nuevo. No entra: los cuatro subtipos de pill, retirar o reescribir pills existentes, cómo una pill pasa a átomo de specIR (pregunta abierta en el inbox de specIR).

## Implementation Path

_Outline the expected implementation route or affected surface._

1) tests/deskops/test_pill_trabajo.py con un desk temporal: add_pill sin work falla; con work=una tarea existente y exit=atom pasa; con work inexistente falla; closeout_verify (o la función que arma su resultado) de esa tarea incluye un aviso que nombra la pill; si se borra el archivo de la tarea, el chequeo de doctor alerta la pill huérfana. 2) implementar, en un worktree (el checkout principal es vivo para stores federados). 3) correr la Validation.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_pill_trabajo.py

## Done When

_Name the observable condition that makes the task complete._

El test nuevo pasa.
