---
sldb:
  by: agent
  at: '2026-12-16T01:00:33Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: alert
# e.g., other_repo
sender_project: deskops
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-15T21:35:31'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-15T22:00:33'
# why the note was acknowledged; empty when no reason was given
ack_reason: 'No es un bug: el cierre siguiente retira del desk los recibos de tareas
  ya cerradas (decisión de JP 2026-12-13); git los conserva en su commit de cierre.
  Corregido en docs/reconstruccion/formato.md.'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# closeout defer borra en su commit los recibos de otra tarea ya cerrada

_Describe the incoming message with enough evidence to triage._

Reproducción en un desk vacío (deskops init):
1. Crear una tarea task.docs, hacerle preflight y disponerlo como aceptado, avanzarla dos veces, closeout verify y closeout commit --no-run. Los recibos quedan en desk/reviews/<tarea-A>/ (preflight-1, evidence-commit-1, evidence-document-1), versionados.
2. Crear otra tarea B, commitearla y correr closeout defer --task B --reason x.
El commit 'desk(drawer): defer B [skip ci]' mueve B al cajón, pero además BORRA los tres recibos de A (git show --stat: 3 archivos de desk/reviews/<A>/ con 52 líneas menos cada uno) y quita 11 líneas de .sldb/store.yaml.
Esperado: el commit del diferido toca solo la tarea B (y su registro en el store), igual que el commit de cierre agrega solo lo que escribió el cierre (atom-el-commit-de-cierre-stagea-solo-lo-que-escribio-el-cierre-en-sldb).
