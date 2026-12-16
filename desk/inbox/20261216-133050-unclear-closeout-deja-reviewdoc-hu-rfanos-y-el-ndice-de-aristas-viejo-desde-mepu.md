---
sldb:
  by: agent
  at: '2026-12-16T16:30:51Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: mepu
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-16T13:30:50'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# closeout deja ReviewDoc huérfanos y el índice de aristas viejo (desde mepu)

_Describe the incoming message with enough evidence to triage._

Reenvío de mepu (nota 2026-11-16): tras 'deskops closeout commit' la tarea sale de desk/tasks/ pero sus ReviewDoc (preflight, bundle, evidence-*) quedan en desk/reviews/ y 'sldb stores check' las da como anchors/doc_lost (5 alertas por tarea; unas 200 en mepu, sigue en PASS). 'deskops advance' falló con 'No lifecycle transition leaves ritual-execution' hasta 'sldb edges rebuild'; 'deskops desk update --apply' no rehace el índice de aristas.
