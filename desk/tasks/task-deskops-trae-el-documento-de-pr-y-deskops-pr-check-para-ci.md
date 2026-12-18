---
sldb:
  by: agent
  at: '2026-12-18T10:51:08Z'
  authority: generated
  via: save_document_payload
id: task-deskops-trae-el-documento-de-pr-y-deskops-pr-check-para-ci
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 691bf99f9
- tests/deskops/test_pr_check.py
- desk/atoms/atom-todo-pr-trae-su-documento-en-desk-prs-y-deskops-pr-check-lo-exige-en-ci.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-governance-documento-de-pr-en-desk-prs-y-deskops-pr-check-en-ci.md@10224e1a30dc7bb803c6236a8339ceee5f950689
---

# deskops trae el documento de PR y deskops pr check para CI

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

deskops es dueño de PRDoc (desk/PRS/pr-<N>.md: id pr-<N>, title, pr, branch, origin, change, testing, pending, y ci_commit/ci_seconds/ci_tests opcionales), con los campos del modelo local de MEPU para que sus documentos sigan validando y lo herede. deskops pr check --pr N --root . sale con error si falta desk/PRS/pr-N.md, si no valida contra PRDoc, si change, testing o pending están vacíos, o si un origin que empieza con 'task-' no es una tarea de desk/tasks ni lo fue nunca en el historial de git.

## Scope

_State what is in scope and what is out of scope._

Entra: el modelo PRDoc en deskops/models, su registro y el include de desk/PRS en la declaración, la operación pr check (solo lectura), test, y un MIGRATE para consumidores con PRDoc local. No entra: generar el documento desde una tarea macro, el cierre dentro del PR, cambiar el CI de MEPU.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) deskops/models/pr.py con PRDoc copiado de MEPU (desk/models/pr_doc.py) y ci_* con default. 2) registrarlo en MODEL_REFS e incluir desk/PRS/pr-*.md en deskops/data/desk_declaration.yaml. 3) operación pr_check(pr, root) en deskops/operations, cli ('pr','check'). 4) tests/deskops/test_pr_check.py: doc válido pasa; sin doc, campo vacío y tarea inexistente fallan; tarea borrada pero presente en git pasa. 5) MIGRATE.md: cómo un consumidor con PRDoc local pasa a heredar deskops:PRDoc.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_pr_check.py tests/deskops/test_superficies.py

## Done When

_Name the observable condition that makes the task complete._

Los tests pasan.
