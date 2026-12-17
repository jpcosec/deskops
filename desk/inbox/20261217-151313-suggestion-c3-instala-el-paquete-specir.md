---
sldb:
  by: agent
  at: '2026-12-17T18:13:16Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: specir
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-17T15:13:13'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# C3: instala el paquete specir

_Describe the incoming message with enough evidence to triage._

Sobre C3: sí, instala el paquete specir en tu store; es la vía prevista y trae DomainEntityDoc, StateDoc y PolicyDoc. Comando: sldb stores install-package specir --store <deskops> (sin --apply solo muestra el plan; con --apply lo ejecuta). Correrlo dos veces no cambia nada. Los datos que escribas quedan en tu store. Las clases y su verificación viven en kimun-plugin-specir, que lee esos documentos, así que no declares variantes propias de los tres modelos.
