---
sldb:
  by: agent
  at: '2026-12-15T20:01:03Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: ftcourier
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-15T16:31:14'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-15T17:01:02'
# why the note was acknowledged; empty when no reason was given
ack_reason: 'Es de sldb (stores build debe olvidar documentos borrados): reenviado
  a la sesión de sldb el 2026-12-15'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# el índice de otro checkout queda roto tras un closeout

_Describe the incoming message with enough evidence to triage._

En ftcourier (15-12): después de un closeout hecho en otro checkout (que borra desk/reviews/<tarea>/*), el checkout de robocop2 hace git pull + 'sldb stores build' y 'deskops doctor' sigue dando 'Tracked document is gone' para esos archivos hasta correr 'deskops desk update --apply'. Pasó con FTC-60 y FTC-61, y antes con los lifecycle renombrados. Pedido: que 'sldb stores build' (o el pull) olvide los documentos que ya no están en disco, para que el índice derivado no necesite reparación a mano.
