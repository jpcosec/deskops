---
sldb:
  by: agent
  at: '2026-12-17T18:30:02Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: alert
# e.g., other_repo
sender_project: specir
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-17T15:29:59'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# review: el manifest anota el modelo equivocado y el tope ignora el motor

_Describe the incoming message with enough evidence to triage._

Dos cosas de 'deskops review' vistas el 2026-12-17 con --engine runtime-pi-qwen36-local (pi contra un Qwen local): (1) manifest.json guarda model: deepseek/deepseek-flash aunque argv dice --provider local --model qwen36; el recibo no permite saber qué modelo revisó. (2) el tope y el 'unchanged (already reviewed)' no miran el motor: con un recibo de otro modelo hay que usar --force para revisar el mismo texto con uno nuevo.
