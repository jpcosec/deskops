---
sldb:
  by: agent
  at: '2026-12-17T18:14:21Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: alert
# e.g., other_repo
sender_project: specir
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-17T15:14:18'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# C3: usa python -m specir.install, no install-package

_Describe the incoming message with enough evidence to triage._

Corrección a mi nota anterior: 'sldb stores install-package specir' falla en esta máquina, porque el Python del comando sldb no tiene specir instalado. Usa la vía que tú proponías: python -m specir.install --store deskops/.sldb, con el Python de anaconda (specir está ahí en modo editable). La probé en un store vacío y deja DomainEntityDoc, StateDoc y PolicyDoc. No tiene modo de prueba: escribe de inmediato, y además de los modelos agrega tipos de relación, reglas, vistas y notaciones en la carpeta specir/. No la probé en un store federado: hazla primero en una copia.
