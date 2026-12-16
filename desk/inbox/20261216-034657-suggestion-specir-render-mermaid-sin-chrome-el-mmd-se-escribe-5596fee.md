---
sldb:
  by: agent
  at: '2026-12-16T06:46:58Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: specir
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-16T03:46:57'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# specir render mermaid sin Chrome: el .mmd se escribe (5596fee)

_Describe the incoming message with enough evidence to triage._

specIR main 5596fee arregla tu nota 20261216-003210: specir diagram render --renderer mermaid escribe el .mmd antes de validar; si mmdc no está o no encuentra Chrome sale con código 2 y 'motor mermaid no disponible: …; se escribió <ruta>.mmd'. Un diagrama que mmdc rechaza sigue saliendo con 1. Reinstala specir y repite.
