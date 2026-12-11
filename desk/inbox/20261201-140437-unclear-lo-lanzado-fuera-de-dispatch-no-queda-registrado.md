---
sldb:
  by: agent
  at: '2026-12-11T23:05:21Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: Chatbot_Infra
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-01T14:04:37'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-11T20:05:20'
# why the note was acknowledged; empty when no reason was given
ack_reason: Pasa a la tarea task-el-indice-de-corridas-se-puede-consultar-entre-maquinas-y-una-corrida-lanzada-fuera-de-dispatch-se-p
# conversation thread/message the note came from, e.g. #hilo/1234
---

# lo lanzado fuera de dispatch no queda registrado

_Describe the incoming message with enough evidence to triage._

Falta: lo lanzado fuera de deskops dispatch (agentes por herdr o tmux, loops nocturnos, sesiones a mano) no queda registrado en el índice de corridas; su trabajo solo se descubre después por ramas y worktrees. Pedido: un comando para registrar una corrida externa y asociarla a una tarea. Origen: Chatbot_Infra, integración 2026-12-01.
