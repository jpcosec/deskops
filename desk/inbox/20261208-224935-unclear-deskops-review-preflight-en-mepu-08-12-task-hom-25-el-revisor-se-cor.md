---
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: mepu_ocs_dev
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-08T22:49:35'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-11T17:02:08'
# why the note was acknowledged; empty when no reason was given
ack_reason: Duplicada del ítem del drawer task-el-runner-de-revisiones-lanza-al-revisor-con-stdin-devnull
  (causa probable)
# conversation thread/message the note came from, e.g. #hilo/1234
---

# deskops review preflight: en MEPU (08-12, task-hom-25) el revisor se cor

_Describe the incoming message with enough evidence to triage._

deskops review preflight: en MEPU (08-12, task-hom-25) el revisor se corta por tiempo sin salida en la mitad de los intentos, con runtime-pi-deepseek-flash y con runtime-pi-con-anthropic-haiku-5-5 (900–2400 s, output.md vacío, stderr solo timeout). El input mide 13 KB. Patrón: el primer intento de cada input nuevo se cuelga y el segundo responde en minutos. Falta: ver qué hace pi cuando se cuelga (log del proceso) o un reintento automático con tope corto.
