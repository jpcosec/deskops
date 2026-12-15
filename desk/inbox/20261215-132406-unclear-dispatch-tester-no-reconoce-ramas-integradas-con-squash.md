---
sldb:
  by: agent
  at: '2026-12-15T20:02:54Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: ftcourier
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-15T13:24:06'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-15T17:02:53'
# why the note was acknowledged; empty when no reason was given
ack_reason: 'Arreglado en deskops 1d6d759c6: el tester reconoce una rama integrada
  con squash comparando el árbol mezclado con el de base'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# dispatch tester no reconoce ramas integradas con squash

_Describe the incoming message with enough evidence to triage._

En ftcourier (15-12), 'deskops dispatch start tester' queda 'en espera: la rama deskops/deskops-e-487c3b64a3c4 de la tarea no está integrada' aunque su contenido entró a dev por PR squash (#138, c117a4e). La regla de JP es integrar con squash, así que el chequeo por ancestría nunca se cumple. Se cerró la tarea con closeout --no-run. Pedido: que el chequeo reconozca el squash (por PR mergeado o por contenido).
