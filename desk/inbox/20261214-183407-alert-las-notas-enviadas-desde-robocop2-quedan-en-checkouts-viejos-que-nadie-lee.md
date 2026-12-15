---
sldb:
  by: agent
  at: '2026-12-15T21:06:51Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: alert
# e.g., other_repo
sender_project: deskops
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-14T18:34:07'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-15T18:06:50'
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Las notas enviadas desde robocop2 quedan en checkouts viejos que nadie lee

_Describe the incoming message with enough evidence to triage._

2026-12-14: en robocop2 el registro de deskops resuelve specir a /mnt/ssd/proyectos/SLDB_1/specir (166 commits atrás) y deskops a /dev/shm/ps/deskops (99 atrás). message send escribe la nota como archivo sin commitear en ese checkout, así que nunca llega al desk que se trabaja (aquí, con origin al día). Encontré 5 notas de otros desks varadas en specir desde el 09-12 (traídas en specir 60cf0de) y 1 mía para deskops (traída aquí). Pedido: que message send entregue por git al checkout canónico (commit + push, o una rama de entrega) o que avise cuando el destino está atrás de su origin.
