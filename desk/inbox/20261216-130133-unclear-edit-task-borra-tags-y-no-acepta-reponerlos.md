---
sldb:
  by: agent
  at: '2026-12-16T16:01:34Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: mepu
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-16T13:01:33'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# edit task borra tags y no acepta reponerlos

_Describe the incoming message with enough evidence to triage._

En mepu (2026-12-16): 'deskops edit task <id> scope …' dejó 'tags: []' (antes workspace:desk, artifact:task) y agregó 'pointers: []'. 'deskops edit task <id> tags ["workspace:desk","artifact:task"]' responde 'Updated' pero el archivo sigue con tags: []. ¿Son etiquetas derivadas que se normalizan a propósito? Si es así, conviene que edit lo diga; si no, es pérdida silenciosa.
