---
sldb:
  by: agent
  at: '2026-12-16T00:35:31Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: alert
# e.g., other_repo
sender_project: deskops
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-15T21:35:31'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# closeout defer borra en su commit los recibos de otra tarea ya cerrada

_Describe the incoming message with enough evidence to triage._

Reproducción en un desk vacío (deskops init):
1. Crear una tarea task.docs, hacerle preflight y disponerlo como aceptado, avanzarla dos veces, closeout verify y closeout commit --no-run. Los recibos quedan en desk/reviews/<tarea-A>/ (preflight-1, evidence-commit-1, evidence-document-1), versionados.
2. Crear otra tarea B, commitearla y correr closeout defer --task B --reason x.
El commit 'desk(drawer): defer B [skip ci]' mueve B al cajón, pero además BORRA los tres recibos de A (git show --stat: 3 archivos de desk/reviews/<A>/ con 52 líneas menos cada uno) y quita 11 líneas de .sldb/store.yaml.
Esperado: el commit del diferido toca solo la tarea B (y su registro en el store), igual que el commit de cierre agrega solo lo que escribió el cierre (atom-el-commit-de-cierre-stagea-solo-lo-que-escribio-el-cierre-en-sldb).
