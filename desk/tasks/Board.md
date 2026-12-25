---
sldb:
  by: agent
  at: '2026-12-25T05:46:43Z'
  authority: generated
  via: save_document_payload
# board-xxx
id: board-001
# Affected workspace or domain
scope: desk
# List of task-xxx paths
tasks:
- desk/tasks/task-el-gate-de-tests-acepta-la-carpeta-test-en-singular.md
- desk/tasks/task-desk-update-registra-las-reglas-propias-del-desk.md
- desk/tasks/task-closeout-commit-se-niega-con-preguntas-abiertas.md
# List of pill-xxx paths
pills: []
# List of ritual-xxx paths
rituals:
- ritual-phase
- ritual-execution
- ritual-closeout
- ritual-testing
- context-review
# DAG phases: id, tasks, integration
phases: []
# e.g., system:sldb
tags:
- system:sldb
- topic:routing
---

# Desk Board

## Purpose

_Explain what this board routes and why it exists._

Route the active execution set for deskops.

## Notes

_Add short operational notes about the current routed set._

No active tasks routed.

## Task Details

_Generated from the task references above._

- El gate de tests acepta la carpeta test en singular [draft] - closeout verify cuenta como evidencia tests un .py bajo un directorio test/ igual que bajo tests/.
- desk update registra las reglas propias del desk [draft] - desk update lista las reglas desk/lifecycle/rule-*.md sin registrar y desk update --apply las registra como RuleDoc; doctor las avisa.
- closeout commit se niega con preguntas abiertas [draft] - closeout commit no cierra una tarea con preguntas abiertas y nombra cada una.
