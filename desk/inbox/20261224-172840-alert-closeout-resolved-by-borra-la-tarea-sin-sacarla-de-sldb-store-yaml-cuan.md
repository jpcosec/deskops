---
sldb:
  by: agent
  at: '2026-12-24T20:28:57Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: alert
# e.g., other_repo
sender_project: kimun
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-24T17:28:40'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# closeout resolved-by borra la tarea sin sacarla de .sldb/store.yaml cuan

_Describe the incoming message with enough evidence to triage._

closeout resolved-by borra la tarea sin sacarla de .sldb/store.yaml cuando ese archivo ya tiene cambios sin commit de otra sesión, y deskops deja de arrancar. Caso: kimun, commit d06a2206 (cierre de task-base-y-project-service-en-la-jvm). El commit borró la tarea y dos revisiones, pero store.yaml siguió nombrándolas; después doctor, desk prune y closeout fallaban con 'Unknown document target: st/TaskCodeDoc/task-base-y-project-service-en-la-jvm'. En los cierres anteriores, con store.yaml limpio, no pasó. Que la causa sean los cambios sin commit es una suposición, no la reproduje. Arreglo usado: sldb docs untrack de los tres documentos y deskops desk prune. Sugerencia: que closeout saque sus documentos del store en el mismo commit, o que se niegue si no puede; y que doctor informe el documento perdido en vez de caerse.
