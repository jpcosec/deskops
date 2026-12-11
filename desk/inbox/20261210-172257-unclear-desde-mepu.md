---
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: mepu_ocs_dev
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-10T17:22:57'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Desde mepu

_Describe the incoming message with enough evidence to triage._

Piloto de make ci-pr: deskops message ack tardó unos 4-5 minutos por nota en un worktree y reescribió 186 documentos .sldb/core/documents/ReviewDoc ajenos al acuse (hubo que revertirlos a mano con git checkout antes de commitear). Visto el 05-12 acusando tres notas desde la rama ci/ci-pr-vitest.
