---
sldb:
  by: agent
  at: '2026-12-11T23:05:17Z'
  authority: generated
  via: create_document
id: task-dispatch-reap-integrate-y-la-busqueda-del-store-funcionan-con-sldb-fuera-de-git-y-desde-cualquier-ch
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-identity-resuelve-repos-y-stores-con-catalog-store-y-store-links-de-sldb
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# dispatch reap/integrate y la búsqueda del store funcionan con .sldb fuera de git y desde cualquier checkout

## Rationale

_Explain why this task exists or the business driver behind it._

Con .sldb en .gitignore (MEPU, 07-12), _commit_run_store falló («paths are ignored … .sldb») y la rama del ejecutor quedó sin integrar, obligando a cherry-pick a mano (deskops/dispatch.py:337-353). Además, promote inbox-to-drawer-task y message send --to deskops desde johanes buscaban el store en /home/jp/proyectos/SLDB_1/deskops/.sldb en vez del checkout propio. La clave del revisor en robocop2 es config local de esa máquina y no entra aquí.

## Goal

_Describe the concrete result this task must produce._

reap commitea los RunDoc con pathspec aunque .sldb esté ignorado (o no necesita commitearlos), y promote/message resuelven el store del desk actual en cualquier checkout o worktree.

## Scope

_State what is in scope and what is out of scope._

Entra: _commit_run_store y la resolución del store en promote y message send. Se apoya en task-identity-resuelve-repos-y-stores-con-catalog-store-y-store-links-de-sldb si esa resolución ya aterriza ahí. No entra: versionar .sldb en los desks ni la clave de robocop2.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/dispatch.py, deskops/cli/commands/promote.py, deskops/cli/commands/message.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_cli.py

## Done When

_Name the observable condition that makes the task complete._

Un test con .sldb en .gitignore integra la rama del ejecutor sin cherry-pick manual, y promote desde un worktree encuentra el store de ese worktree.
