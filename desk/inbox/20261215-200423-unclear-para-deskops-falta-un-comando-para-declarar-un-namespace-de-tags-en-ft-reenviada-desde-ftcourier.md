---
sldb:
  by: agent
  at: '2026-12-15T23:04:24Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: ftcourier
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-15T20:04:23'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Para deskops: falta un comando para declarar un namespace de tags. En ft (reenviada desde ftcourier)

_Describe the incoming message with enough evidence to triage._

Para deskops: falta un comando para declarar un namespace de tags. En ftcourier, FTC-12, 16 y 19 tenían ruta-critica:1 sin namespace declarado y deskops edit task fallaba (SLDBRuleViolationError tag_namespace); el 02-12 se declaró a mano en .sldb/store.yaml y desk/atoms/tag-namespaces.yaml, como hito el 01-12. deskops no debería aceptar un tag de un namespace no declarado si después bloquea la edición de la tarea.
