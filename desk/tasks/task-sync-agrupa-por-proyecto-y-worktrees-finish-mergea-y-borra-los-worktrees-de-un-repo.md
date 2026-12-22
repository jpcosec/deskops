---
sldb:
  by: agent
  at: '2026-12-22T02:33:37Z'
  authority: generated
  via: create_document
id: task-sync-agrupa-por-proyecto-y-worktrees-finish-mergea-y-borra-los-worktrees-de-un-repo
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references:
- desk/inbox/20261221-213702-suggestion-worktrees-con-due-o-y-fecha-de-salida-heur-stica-para-sync-y-el-ciclo-de-vida.md
depends_on: []
pills: []
files:
- deskops/sync_probe.py
- deskops/operations/sincronia.py
- deskops/operations/worktrees.py
- deskops/operations/interface.py
- tests/deskops/test_sync.py
- tests/deskops/test_worktrees.py
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# sync agrupa por proyecto y worktrees finish mergea y borra los worktrees de un repo

## Rationale

_Explain why this task exists or the business driver behind it._

Pedido de JP 2026-12-21 (nota 20261221-213702 del inbox): sync cuenta como repos distintos las copias de un mismo proyecto en cada máquina, y los worktrees quedan abandonados después de integrar.

## Goal

_Describe the concrete result this task must produce._

deskops sync da una fila por proyecto con sus copias por máquina y sus worktrees clasificados. deskops worktrees finish, en un repo, muestra qué worktrees puede integrar y borrar, y con --apply lo hace.

## Scope

_State what is in scope and what is out of scope._

Entra: la salida de sync por proyecto, los estados de worktree, el comando worktrees finish para un repo local, pruebas y referencia del CLI. No entra: crear worktrees ligados a una tarea, el límite por repo, avanzar o borrar en máquinas remotas, ni cerrar tareas del desk.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/sync_probe.py agrega la fecha del último commit, si el worktree está bloqueado y si su HEAD suelto está en alguna rama. deskops/operations/sincronia.py agrupa las filas por proyecto (owner/name del remoto) y clasifica cada worktree: activo (PR abierto o último commit de 7 días o menos), terminado (PR integrado en ese commit), base (sin commits propios), fantasma (la carpeta no existe), abandonado (más de 7 días y sin PR abierto) o no_revisado. deskops/operations/worktrees.py implementa finish: sin --apply solo informa. Con --apply mergea con squash, uno a la vez, solo el PR abierto que no es borrador, que GitHub da por CLEAN y cuyo head es el commit local; después borra el worktree y su rama local. Nunca toca un worktree con cambios, con archivos ignorados que no sean caché, con submódulos con trabajo, bloqueado o en uso por un proceso.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops/test_sync.py tests/deskops/test_worktrees.py tests/deskops/test_superficies.py

## Done When

_Name the observable condition that makes the task complete._

sync da una fila por proyecto y no por máquina. finish sin --apply no cambia nada; con --apply borra los terminados, los que son copia de la base y los fantasmas, mergea los PRs listos y explica por qué deja cada uno de los demás. Las pruebas cubren cada estado y cada motivo para no borrar.
