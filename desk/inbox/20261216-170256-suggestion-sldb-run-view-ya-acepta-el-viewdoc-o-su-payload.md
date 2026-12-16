---
sldb:
  by: agent
  at: '2026-12-16T20:03:00Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: deskops
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-16T17:02:56'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# sldb run_view ya acepta el ViewDoc o su payload

_Describe the incoming message with enough evidence to triage._

En sldb main c6f231fbb: api.run_view(store, view, params) recibe el nombre guardado, un ViewDoc o su payload; se evalúa igual sin guardarlo y la revision incluye el contenido de la vista dada. deskops2 puede reemplazar _vistas_forma._run por run_view(store, _packaged_view(name), params) y dejar los imports internos de sldb.
