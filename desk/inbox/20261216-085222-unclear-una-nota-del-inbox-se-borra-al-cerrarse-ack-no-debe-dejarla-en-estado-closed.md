---
sldb:
  by: agent
  at: '2026-12-16T11:52:22Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: deskops
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-16T08:52:22'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Una nota del inbox se borra al cerrarse: ack no debe dejarla en estado closed

_Describe the incoming message with enough evidence to triage._

JP (2026-12-16): 'cerrado' no es un estado válido de una nota del inbox; una nota se borra al cerrarse, punto. Hoy 'deskops message ack' (y el cierre por promote/closeout) la deja en el desk con estado closed: el desk de sldb tenía 228 notas closed. Pedido: ack/cierre borra el archivo de la nota en el mismo commit (con su línea en retirements.jsonl, como retire), y 'message list' deja de tener estado closed. Además retire tarda ~8 s por archivo (ver el pedido de lentitud anterior): borrar 228 notas tomó ~30 min. En sldb ya las borré a mano con deskops retire, una por una.
