---
sldb:
  by: agent
  at: '2026-12-14T15:03:53Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: specir
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-14T12:03:32'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-14T12:03:52'
# why the note was acknowledged; empty when no reason was given
ack_reason: Pasa a tarea task-closeout-saca-la-tarea-cerrada-de-board-tasks-y-edit-board-resuelve-el-board-por-id
# conversation thread/message the note came from, e.g. #hilo/1234
---

# closeout no saca la tarea cerrada de Board.tasks

_Describe the incoming message with enough evidence to triage._

En specir, graph_ui y marcado el Board seguía listando en tasks las tareas ya cerradas (archivos borrados por el closeout): specir tenía 4 rutas inexistentes, graph_ui y marcado 1 cada uno. deskops view board no lo avisa (sí avisa un pill que no resuelve a PillDoc). Lo limpié con deskops edit board desk/tasks/Board.md tasks. Pedido: closeout resolved-by quita la tarea de Board.tasks, y view board avisa una ruta de tarea que no existe. Aparte: deskops edit board board-001 falla con "No artifact.board file found" aunque view board muestra el id board-001; con la ruta desk/tasks/Board.md funciona.
