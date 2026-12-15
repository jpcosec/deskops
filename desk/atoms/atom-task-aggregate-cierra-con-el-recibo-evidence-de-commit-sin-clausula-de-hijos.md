---
sldb:
  by: agent
  at: '2026-12-15T21:35:08Z'
  authority: generated
  via: create_document
id: atom-task-aggregate-cierra-con-el-recibo-evidence-de-commit-sin-clausula-de-hijos
title: task.aggregate cierra con el recibo evidence de commit, sin cláusula de hijos
five_wh_one_plus: what
tags:
- system:deskops
- topic:tasks
- topic:closeout
pointers: []
---

# task.aggregate cierra con el recibo evidence de commit, sin cláusula de hijos

## Answer

El tipo task.aggregate (TaskAggregateDoc en deskops/core/models/task_types.py) se activa cuando todas sus dependencias están cerradas (deskops/data/rules/rule-activation-task-aggregate.md) y su regla de cierre (deskops/data/rules/rule-closeout-task-aggregate.md) pide un único recibo: evidence de tipo commit, aceptado e intacto. No hay cláusula de hijos: TaskDoc no declara un campo children que la regla pueda pedir, así que ningún doc debe afirmar que task.aggregate exige evidencia de hijos para cerrar.
