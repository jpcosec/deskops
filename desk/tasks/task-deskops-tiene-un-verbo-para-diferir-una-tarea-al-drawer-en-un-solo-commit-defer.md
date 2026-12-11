---
sldb:
  by: agent
  at: '2026-12-11T23:05:18Z'
  authority: generated
  via: create_document
id: task-deskops-tiene-un-verbo-para-diferir-una-tarea-al-drawer-en-un-solo-commit-defer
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

# deskops tiene un verbo para diferir una tarea al drawer en un solo commit (defer)

## Rationale

_Explain why this task exists or the business driver behind it._

JP pidió que las tareas diferidas salgan de desk/tasks, pero no hay verbo: closeout commit --no-run exige evidencia que una diferida nunca tiene, y supersede funciona pero dice «el tema ya no existe», no lleva el ítem del drawer en su commit, no admite [skip ci] ni trailers y deja «still referenced by» en las macros. En MEPU costó 26 tareas hechas a mano con tres comandos cada una.

## Goal

_Describe the concrete result this task must produce._

`deskops defer task <id>` (o closeout defer) mueve la tarea a desk/drawer/tasks/<id>.md con estado deferred en un solo commit con [skip ci] y reason/ref, y saca o marca sus depends_on en las macros que la citan.

## Scope

_State what is in scope and what is out of scope._

Entra: el verbo defer, el commit único y el tratamiento de depends_on entrantes. No entra: promover del drawer a tarea (ya existe con add task --from-drawer) ni cambiar supersede.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/services/drawer.py, deskops/services/closure.py, deskops/cli/registry.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_cli.py tests/test_closeout.py

## Done When

_Name the observable condition that makes the task complete._

Un test difiere una tarea citada por una macro: la tarea queda en el drawer commiteada, la macro ya no la referencia como abierta y el commit lleva la razón.
