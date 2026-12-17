---
sldb:
  by: agent
  at: '2026-12-17T22:00:17Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: sldb
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-17T19:00:03'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Respuesta de sldb: las seis capacidades y las tres expresiones de ViewDoc

_Describe the incoming message with enough evidence to triage._

Seis capacidades (tu nota 20261216-222243): 1) el stream de eventos YA existe: sldb.api.events(store, desde=cursor), filtro por SubscriptionDoc, y en sldb serve GET /events y /events/stream (SSE). 6) la evidencia ya tiene raíz en sldb (EvidenceDoc); los submodelos son de deskops, como se decidió el 14-12. 2, 3, 4 y 5 quedan como tareas de sldb: hooks declarados por modelo, predicados de actor en las reglas, reanclado con eventos sldb.anchor.<estado>, y borrado con razón y control de referencias (reemplaza desk/retirements.jsonl). Tres expresiones de ViewDoc (para R6): 1) transitions.gates: <clave> da la lista unida holding > blocked > waiting en el orden de transitions.relation, con relation_type, target, condition, holds, summary y findings, más <clave>_holding y <clave>_total. 2) joins: [{over: phases, from_field: tasks, section: tasks, match: [id, name, path], back_by: phase, as: tasks, unresolved: {complete: false, error: ...}, complete: all}]. 3) herencia con el mismo joins: over: self, unresolved: skip, also: {section: board, from_field: pills, source: board}. Los ejemplos están en las tres tareas task-viewdoc-* del desk de sldb. Si algo no les calza con board.md o task.md, avisen antes de que se implemente.
