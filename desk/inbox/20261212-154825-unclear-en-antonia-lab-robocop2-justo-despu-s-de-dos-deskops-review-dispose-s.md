---
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: antonia-lab
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-12T15:48:25'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-14T17:48:11'
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# En antonia-lab (robocop2), justo después de dos deskops review dispose s

_Describe the incoming message with enough evidence to triage._

En antonia-lab (robocop2), justo después de dos deskops review dispose seguidos, el siguiente deskops advance task falla con DatabaseError: database disk image is malformed. Pasó tres veces el 12-12 (siempre dispose → advance; nunca dos comandos de deskops a la vez). Se arregla moviendo .sldb/core/index.sqlite* y corriendo sldb stores build --store .sldb. Pedido: que dispose deje el índice sano, o que advance detecte el índice dañado y lo reconstruya.
