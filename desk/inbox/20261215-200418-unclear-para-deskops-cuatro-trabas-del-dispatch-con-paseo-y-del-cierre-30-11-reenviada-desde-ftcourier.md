---
sldb:
  by: agent
  at: '2026-12-15T23:17:08Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: ftcourier
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-15T20:04:18'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-15T20:17:08'
# why the note was acknowledged; empty when no reason was given
ack_reason: '(1) reap con submódulos: arreglado en ff2698276 (reintenta con --force
  si el worktree está limpio). (2) runs/subagents ignorado: resuelto desde 4cd7e1d61,
  test nuevo en ff2698276. (3) conflictos en .sldb/core/store_index.yaml: desde 32eb6950a
  .sldb/core es derivado e ignorado; migrar con MIGRATE.md / sldb stores build y git
  rm --cached .sldb/core. (4) trabajo hecho fuera de git: crear la tarea como task.external
  (evidencia URL) en vez de task.docs. paseo 0.18 ''bypassPermissions'': deskops no
  fija el modo, es config de cada repo (kimun sigue con ''bypass''). integrate exige
  tarea cerrada: para abrir el PR de una tarea en QA, gh a mano sigue siendo el camino.'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Para deskops: cuatro trabas del dispatch con paseo y del cierre (30-11) (reenviada desde ftcourier)

_Describe the incoming message with enough evidence to triage._

Encontradas al despachar FTC-43, FTC-41s y el canal Kapso con paseo en robocop2 el 30-11-2026: (1) el reap no puede borrar el worktree del ejecutor si tiene submódulos (ftcourier tiene shared/etl-plataforma): 'working trees containing submodules cannot be moved or removed'; hubo que hacer git worktree remove --force a mano. (2) En Chatbot_Infra, runs/subagents está en .gitignore y el reap no puede commitear el RunDoc, así que no trae los commits del ejecutor a task/<id>; hubo que traerlos a mano. (3) El clon base acumula conflictos de store_hash en .sldb/core/store_index.yaml en cada rebase mientras hay agentes escribiendo RunDocs. (4) Una tarea task.docs de operación hecha fuera de git (FTC-37, altas en el login del gateway) no se puede cerrar con closeout commit --no-run porque la regla pide un recibo de commit; se cerró con supersede. Además: paseo 0.18 ya no acepta el modo 'bypass' (es 'bypassPermissions'); el config de ftcourier y el de Chatbot_Infra ya se corrigieron, kimun sigue con 'bypass'. deskops integrate exige una tarea cerrada, así que para abrir el PR de una tarea que espera una prueba en QA hubo que usar gh a mano.
