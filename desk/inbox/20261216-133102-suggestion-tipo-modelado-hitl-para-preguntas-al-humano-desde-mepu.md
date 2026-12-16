---
sldb:
  by: agent
  at: '2026-12-16T16:31:03Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: mepu
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-16T13:31:02'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# tipo modelado hitl para preguntas al humano (desde mepu)

_Describe the incoming message with enough evidence to triage._

Reenvío de mepu (nota 2026-11-18; relacionada con 20261115-194443): falta un tipo de artefacto para preguntas que solo el humano responde. mepu usa desk/hitl/ como markdown libre fuera del store. Haría falta un modelo (pregunta, opciones, estado, respuesta con fecha y cita, qué bloquea) y su verbo en 'deskops add'.
