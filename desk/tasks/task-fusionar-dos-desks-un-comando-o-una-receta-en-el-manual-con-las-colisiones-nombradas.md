---
sldb:
  by: agent
  at: '2026-12-11T23:05:14Z'
  authority: generated
  via: create_document
id: task-fusionar-dos-desks-un-comando-o-una-receta-en-el-manual-con-las-colisiones-nombradas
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
task_type: task.decision
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Fusionar dos desks: un comando o una receta en el manual, con las colisiones nombradas

## Rationale

_Explain why this task exists or the business driver behind it._

Al juntar los desks de psp_chatbot y grifo_chatbot en labchile_chatbots no hubo verbo: se editó desk/config.json a mano y los documentos de andamiaje con el mismo id (board-001, rituales, pills.md, tag-namespaces.yaml) chocaron, quedando el board de un desk solo en la historia de git. Cambiar project_identity ya tiene verbo: `deskops repo whoami --set` (deskops/cli/registry.py:1238), y editar un pill de desk/contexts/ pasa por deskops/services/replace.py (_MODELED_PREFIXES mapea desk/contexts/ a pill).

## Goal

_Describe the concrete result this task must produce._

Una decisión de JP y, según ella, un comando `deskops desk merge` o una receta en el manual que nombre las colisiones de ids de andamiaje y qué se hace con cada una, sin perder el board de ningún desk.

## Scope

_State what is in scope and what is out of scope._

Entra: la decisión y la receta o comando de fusión. No entra: cambiar project_identity ni editar la portada de pills, que ya tienen vía (whoami --set y replace).

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/cli/commands/desk.py, deskops/services/replace.py, deskops/task_migrations.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_cli.py

## Done When

_Name the observable condition that makes the task complete._

La decisión está escrita y fusionar dos desks de prueba con el comando o la receta no pierde documentos de andamiaje de ninguno de los dos.
