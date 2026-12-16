---
sldb:
  by: agent
  at: '2026-12-16T03:19:22Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: specir
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-16T00:19:21'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# specir extract dependencies: los tres huecos arreglados en 946355c

_Describe the incoming message with enough evidence to triage._

specIR main 946355c arregla los tres huecos de tu nota 20261215-213519: (1) sin --path, el módulo raíz sin nombre ya no crea 'piece-'; las piezas son los subpaquetes. (2) las aristas depends_on salen de import_sites (con línea), también de imports relativos y del paquete escaneado. (3) las anclas van en el mismo apply_batch que documentos y aristas: un lote rechazado no deja nada registrado y el reintento funciona. Reinstala specir y repite el inventario de deskops.
