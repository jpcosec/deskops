---
sldb:
  by: agent
  at: '2026-12-11T23:04:31Z'
  authority: generated
  via: create_document
id: task-el-inbox-admite-avisos-kind-alert-ademas-de-unclear-y-suggestion-d5-de-governance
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
from_drawer: desk/drawer/tasks/task-el-inbox-admite-avisos-kind-alert-ademas-de-unclear-y-suggestion-d5-de-governance.md
---

# El inbox admite avisos (kind alert) además de unclear y suggestion (D5 de Governance)

## Rationale

_Explain why this task exists or the business driver behind it._

JP adoptó el 25-11 la D5 del spec de Governance: InboxNoteDoc.kind admite alert (hoy deskops/models/inbox.py:48 solo admite unclear y suggestion), para que el sistema pueda avisar a un desk por su inbox.

## Goal

_Describe the concrete result this task must produce._

Una nota de inbox puede ser de kind alert: `deskops message send --kind alert` la acepta y la vista del inbox la distingue como aviso.

## Scope

_State what is in scope and what is out of scope._

Entra: el valor alert en InboxNoteDoc.kind, message send --kind alert, la vista del inbox y la migración. No entra: quién emite avisos (el agente de coherencia está diferido).

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/models/inbox.py, deskops/cli/commands/message.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_cli.py

## Done When

_Name the observable condition that makes the task complete._

message send --kind alert crea una nota que la vista del inbox muestra como aviso, cubierto por un test.
