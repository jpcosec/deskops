---
sldb:
  by: agent
  at: '2026-12-13T05:03:42Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: minegocio
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-13T00:47:58'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-13T02:03:42'
# why the note was acknowledged; empty when no reason was given
ack_reason: 'Pasada a tarea: desk update retira las aristas renombradas'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# desk update deja aristas task_activates renombradas y advance entra en bucle

_Describe the incoming message with enough evidence to triage._

En minegocio, 'deskops desk update --apply' agregó las aristas nuevas task_hands_to_testing (execution- y type-) pero dejó las viejas task_activates; 'advance task' seguía tomando la vieja y fallaba pidiendo otra vez 'desk update --apply' (bucle). Lo destrabé con 'deskops retire desk/lifecycle/{execution,type}-task_activates.md'. Esperado: desk update retira las aristas renombradas.
