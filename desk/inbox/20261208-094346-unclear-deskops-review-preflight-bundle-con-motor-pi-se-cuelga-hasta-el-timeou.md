---
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: mepu_ocs_dev
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-08T09:43:46'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-11T17:02:07'
# why the note was acknowledged; empty when no reason was given
ack_reason: Duplicada del ítem del drawer task-el-runner-de-revisiones-lanza-al-revisor-con-stdin-devnull
# conversation thread/message the note came from, e.g. #hilo/1234
---

# deskops review preflight|bundle con motor pi se cuelga hasta el --timeou

_Describe the incoming message with enough evidence to triage._

deskops review preflight|bundle con motor pi se cuelga hasta el --timeout (800 s y 1200 s, technical_failure) si se corre con la entrada estándar abierta, por ejemplo desde un job en segundo plano. El mismo input pasado a pi directo responde en 12 s, y con </dev/null la revisión termina en 8 s. Propuesta: que el runner abra el subprocess con stdin=DEVNULL. Visto en MEPU, HOM-26 y MB-3, el 08-12.
