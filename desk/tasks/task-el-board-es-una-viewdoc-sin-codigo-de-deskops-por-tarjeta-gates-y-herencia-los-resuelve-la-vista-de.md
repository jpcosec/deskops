---
sldb:
  by: agent
  at: '2026-12-09T23:18:32Z'
  authority: generated
  via: create_document
id: task-el-board-es-una-viewdoc-sin-codigo-de-deskops-por-tarjeta-gates-y-herencia-los-resuelve-la-vista-de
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
task_type: task.refactor
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# El board es una ViewDoc sin código de deskops por tarjeta: gates y herencia los resuelve la vista de sldb

## Rationale

_Explain why this task exists or the business driver behind it._

Plan del plugin (D1): deskops solo muestra. Hoy cada tarjeta del board todavía corre en Python los gates del ciclo de vida (147 ms de 450 en el desk de deskops) y la herencia de la tarea (85 ms). La evidencia de cierre ya salió a la vista (638df6a6f).

## Goal

_Describe the concrete result this task must produce._

board.md declara transitions en la sección tasks y la vista de sldb entrega los gates de cada tarjeta evaluados sobre el payload con herencia; _gates y _effective salen del board.

## Scope

_State what is in scope and what is out of scope._

Entra: adoptar en board.md lo que sldb agregue (transitions con modelo del nodo, todas las aristas, payload heredado) y borrar _gates/_effective del board. Sale: la vista de tarea (sigue con next y la vista previa de closeout verify) y el diseño de la herencia en sldb (nota enviada a sldb 2026-12-09).

## Implementation Path

_Outline the expected implementation route or affected surface._

Esperar la respuesta de sldb a la nota del 2026-12-09 sobre herencia y transitions en vistas; adoptar; comparar el JSON del board con el golden y una tarea que hereda.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_view.py
- deskops view board --format json

## Done When

_Name the observable condition that makes the task complete._

El board no llama a show_task ni a task_record por tarjeta y su JSON es igual al de hoy para tareas con y sin herencia.
