---
sldb:
  by: agent
  at: '2026-12-11T23:05:08Z'
  authority: generated
  via: create_document
id: task-el-indice-de-corridas-se-puede-consultar-entre-maquinas-y-una-corrida-lanzada-fuera-de-dispatch-se-p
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

# El índice de corridas se puede consultar entre máquinas y una corrida lanzada fuera de dispatch se puede registrar

## Rationale

_Explain why this task exists or the business driver behind it._

Los ejecutores deskops-e-* de robocop2 (8 worktrees en Chatbot_Infra, 27 en mepu) no aparecen en el desk de la máquina local, porque runs/subagents/ no se versiona entero (.gitignore ignora session.jsonl, y el índice vive en el checkout de cada máquina). Y lo lanzado por herdr/tmux o a mano nunca entra al índice: su trabajo se descubre después por ramas y worktrees.

## Goal

_Describe the concrete result this task must produce._

El índice de corridas (qué corrió, para qué tarea, en qué máquina/estado) es consultable desde otra máquina o está versionado, y hay un comando para registrar una corrida externa asociándola a una tarea.

## Scope

_State what is in scope and what is out of scope._

Entra: un comando de registro de corridas externas y la forma de publicar/consultar el índice entre máquinas. No entra: unificar los worktrees entre máquinas ni cosechar sesiones ajenas automáticamente.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/dispatch.py, deskops/services/tasks.py, deskops/queue.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_queue_cli.py tests/test_cli.py

## Done When

_Name the observable condition that makes the task complete._

Una corrida registrada a mano aparece en el índice junto a las de dispatch, y el índice se puede leer desde otro checkout sin ssh a la máquina de origen o está versionado en git.
