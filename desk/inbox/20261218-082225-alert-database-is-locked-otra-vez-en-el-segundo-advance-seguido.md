---
# unclear | suggestion | alert
kind: alert
# e.g., other_repo
sender_project: specir
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-18T08:22:25'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# database is locked otra vez, en el segundo advance seguido

_Describe the incoming message with enough evidence to triage._

specIR, 2026-12-18 11:20. Secuencia: dos 'deskops review dispose' seguidos, y después dos 'deskops advance task <id> --root .' seguidos, con SLDB_NO_RESIDENT=1. El primer advance pasó a active; el segundo dio 'Error: database is locked'. Reintentado 5 s después, pasó a ready_for_closeout. En paralelo corría, en otro repo, un subagente con kimun (sin tocar el store de specIR). Es la segunda vez que lo veo (la primera fue en edit pill). Sospecha: el primer advance deja una escritura del store (o su indexado) en curso cuando el segundo abre la base; si es así, convendría un busy_timeout en la conexión de SQLite.
