---
sldb:
  by: agent
  at: '2026-12-22T02:50:03Z'
  authority: generated
  via: save_document_payload
id: task-sync-agrupa-por-proyecto-y-worktrees-finish-mergea-y-borra-los-worktrees-de-un-repo
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 3df47a05b
- tests/deskops/test_worktrees.py
- tests/deskops/test_sync.py
- atom-deskops-worktrees-finish-mergea-y-borra-solo-los-worktrees-que-no-pierden-nada
- atom-deskops-sync-informa-el-trabajo-sin-integrar-de-todas-las-maquinas-y-no-cambia-nada
- .claude/skills/deskops-workflow/references/deskops-cli.md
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
atoms:
- atom-deskops-worktrees-finish-mergea-y-borra-solo-los-worktrees-que-no-pierden-nada
- atom-deskops-sync-informa-el-trabajo-sin-integrar-de-todas-las-maquinas-y-no-cambia-nada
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

deskops/sync_probe.py agrega los días sin movimiento (último commit o último checkout), si el worktree está bloqueado y cuál es el clon mismo. deskops/operations/sincronia.py agrupa por owner/name del remoto; la máquina es el name de sync.hosts, y un repo sin remoto va en su propia fila. Estado de cada worktree, gana la primera regla que calce: fantasma (la carpeta no existe), no_revisado (git o GitHub no respondió), activo (PR abierto en ese commit), terminado (PR integrado en ese commit), base (sin commits propios y con un día o más), activo (7 días o menos), abandonado. deskops/operations/worktrees.py implementa finish: los estados terminado y base se borran, el fantasma pierde solo su registro (su rama queda; si sus commits están sueltos se guardan en rescate/<nombre>-<sha>) y el activo con PR se mergea con squash si no es borrador, su head es el commit local, apunta a la base, GitHub lo da por CLEAN y tiene checks en verde. Se consulta con gh parado en el repo. Un worktree con cambios, ignorados que no sean caché, submódulos con trabajo, bloqueado, con una operación de git a medias o usado por un proceso (/proc) se queda.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops/test_sync.py tests/deskops/test_worktrees.py tests/deskops/test_superficies.py

## Done When

_Name the observable condition that makes the task complete._

sync da una fila por proyecto y no por máquina. finish sin --apply no cambia nada; con --apply borra los terminados, los que son copia de la base y los fantasmas, mergea los PRs listos y explica por qué deja cada uno de los demás. Las pruebas cubren cada estado y cada motivo para no borrar.
