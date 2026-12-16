---
sldb:
  by: agent
  at: '2026-12-16T16:44:51Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: deskops
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-16T13:44:51'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Sin herencia de criterio: doctor avisa si una hija repite el Done When o la Validation de su aggregate

_Describe the incoming message with enough evidence to triage._

`doctor` avisa cuando el Done When o la Validation de una hija repite los de su aggregate. `inherit_acceptance_context` sigue en false por defecto, y `add task` no copia el criterio del padre.

Desde antonia-lab, 16-12, por orden de JP. Contexto: UI-C5-S son 14 microtareas de pantalla bajo una macro, con F2 como fase de pruebas. Cada pantalla pasó entre el 60 y el 80 % de su tiempo esperando pruebas pesadas (navegador por todas las rutas, capturas, check completo, duplicación de todo el repo). El criterio de la macro se copió en cada micro, y el encargo del ejecutor lo armaba un script del coordinador fuera de deskops.
