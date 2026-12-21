---
sldb:
  by: agent
  at: '2026-12-21T22:22:37Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: deskops
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-21T19:22:27'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# doctor valida cada tarea contra su modelo y sync pone al día los clones base

_Describe the incoming message with enough evidence to triage._

Pedido de Governance 20261121-040358 que no entra en deskops sync. (1) doctor debe validar cada tarea contra su modelo: cinco tareas inválidas en shared_llm-gateway (status superseded o deferred con history vacío, o draft con historia de closeout) pasaban con 'Desk is healthy', y una sola inválida bota 'sldb find'. (2) Puesta al día automática: deskops sync solo informa; falta un modo que avance por fast-forward los clones base limpios y actualice el catálogo de la máquina coordinadora.
