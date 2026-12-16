---
sldb:
  by: agent
  at: '2026-12-16T16:30:57Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: mepu
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-16T13:30:56'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# store enlazado con ruta relativa rota desde otro clon; error TaskCodeDoc confuso (desde mepu)

_Describe the incoming message with enough evidence to triage._

Reenvío de mepu (nota 2026-11-17, robocop2): el enlace del store a deskops (../../SLDB_1/deskops/.sldb) resolvía a una ruta inexistente desde otro clon; 'sldb stores add … --replace' lo arregla en store_index pero store.yaml conserva la ruta vieja. Tareas nuevas no estaban en el índice de aristas y 'deskops advance' fallaba con 'no linked store named TaskCodeDoc' hasta 'sldb stores update': el mensaje confunde Modelo:nombre con alias:ref.
