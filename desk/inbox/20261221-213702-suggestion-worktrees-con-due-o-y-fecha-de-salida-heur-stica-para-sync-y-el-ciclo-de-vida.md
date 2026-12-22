---
sldb:
  by: agent
  at: '2026-12-22T00:38:05Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: deskops
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-21T21:37:02'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Worktrees con dueño y fecha de salida: heurística para sync y el ciclo de vida

_Describe the incoming message with enough evidence to triage._

Pedido de JP (2026-12-21): tratar los worktrees distinto de los repos, para que no queden abandonados. Un repo es permanente; un worktree es temporal, con dueño y fecha de salida.

Medición de ese día en las tres máquinas: 56 repos distintos y 120 worktrees (15 en el equipo local, 16 en robocop1, 89 en robocop2). De los 89 de robocop2, 79 eran fantasmas: la carpeta se borró sin `git worktree remove` y git seguía anotándola. Doce de esos estaban en ramas con commits sin subir; ningún commit quedó fuera de una rama. Los 79 registros se limpiaron ese día, con respaldo en robocop2:/mnt/ssd/respaldo-worktrees-fantasma-20261221, sin borrar ramas.

Reglas propuestas:
1. Nacen con dueño: se crean con deskops, ligados a una tarea, siempre en <repo>/.worktrees/<tarea>. Nunca en /tmp, /dev/shm ni carpetas hermanas.
2. Mueren con la tarea: al integrar el PR y cerrar la tarea se borran el worktree y su rama.
3. `deskops sync` cuenta repos distintos (hoy da una fila por repo y máquina, y eso infla el número) y muestra los worktrees en su propia tabla, con un estado:
   - activo (tarea abierta): nada.
   - terminado (PR integrado en ese mismo commit y sin cambios): lo borra.
   - fantasma (la carpeta ya no existe): guarda en una rama los commits que no estén en ninguna y limpia el registro.
   - abandonado (sin tarea o más de 7 días quieto): sube sus commits como rama y avisa. Con cambios sin commitear no lo toca.
4. Límite: si un repo pasa de 3 worktrees, deskops avisa antes de crear otro.

Orden: primero el punto 3 en modo informe, después el borrado con --apply, y al final los puntos 1 y 2. Los umbrales (7 días, 3 worktrees) son iniciales.

Cuidados: un worktree con submódulos no se borra sin --force, así que antes hay que revisar los submódulos. Antes de limpiar fantasmas conviene respaldar .git/worktrees. Depende de `deskops sync` (PR #14).
