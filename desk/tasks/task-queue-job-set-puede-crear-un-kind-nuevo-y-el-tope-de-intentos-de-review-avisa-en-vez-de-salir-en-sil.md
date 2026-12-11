---
sldb:
  by: agent
  at: '2026-12-11T23:05:10Z'
  authority: generated
  via: create_document
id: task-queue-job-set-puede-crear-un-kind-nuevo-y-el-tope-de-intentos-de-review-avisa-en-vez-de-salir-en-sil
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-las-rutas-y-credenciales-de-maquina-de-dispatch-e-integrate-salen-de-desk-config-json-a-config-local
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# queue job set puede crear un kind nuevo y el tope de intentos de review avisa en vez de salir en silencio

## Rationale

_Explain why this task exists or the business driver behind it._

Del piloto MEPU UI-122: `queue job set` solo edita kinds ya declarados y rechaza uno nuevo con «Unknown queue job» (deskops/queue.py:301 en set_job_field), así que crear dispatch-*/integrate exige editar el JSON a mano y el manual no lo dice. Y review preflight con --max-attempts 2 no corría la tercera revisión ni avisaba (hubo que pasar --max-attempts 4): el camino que devuelve None en deskops/services/review.py:558-570 sigue sin salida visible para quien llama. El punto 1 de la nota (DispatchConfig exige campos de máquina) ya está resuelto en el código: esos campos son opcionales y el validador solo los exige al usar dispatch (deskops/config.py:78-108).

## Goal

_Describe the concrete result this task must produce._

`deskops queue job set <kind-nuevo> …` crea la entrada validándola como QueueJob, el manual lo dice, y agotar --max-attempts en review termina con un mensaje que nombra el tope y cómo seguir (--force o subir el tope).

## Scope

_State what is in scope and what is out of scope._

Entra: set_job_field para kinds nuevos, el mensaje al agotar intentos y el manual de queue/review. No entra: mover claves de máquina a config.local.json (tarea del drawer sobre rutas y credenciales) ni cambiar el tope por defecto.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/queue.py, deskops/services/review.py, deskops/config.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_queue.py tests/test_queue_cli.py tests/test_review_command.py

## Done When

_Name the observable condition that makes the task complete._

Un test crea un kind nuevo con queue job set en un desk temporal, y un test de review muestra el aviso al llegar al tope sin correr otra revisión.
