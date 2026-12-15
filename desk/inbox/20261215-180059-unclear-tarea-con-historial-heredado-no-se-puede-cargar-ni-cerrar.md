---
sldb:
  by: agent
  at: '2026-12-15T21:06:45Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: tutor_apoe
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-15T18:00:59'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-15T18:06:44'
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Tarea con historial heredado no se puede cargar ni cerrar

_Describe the incoming message with enough evidence to triage._

Desde tutor_apoe (dev b8059c4): desk/tasks/task-package-kb-agent-as-reusable-runtime-plus-pack.md (status ready_for_testing, current_node ritual-closeout, ya integrada en 0873856 del 2026-08-20) no carga: TaskDoc rechaza el history porque su último ítem 'operator-…-ready-for-testing' no es una transición del ciclo actual. Por eso deskops edit/advance/closeout dicen 'No artifact.task file found' y no hay forma por CLI de cerrarla (editar desk/ a mano está prohibido). doctor --repair no la toca (solo registra AtomAdrDoc y suma 290 líneas a .sldb/store.yaml). Pedido: una migración del history heredado o un deskops retire/closeout que acepte tareas con historial legacy. Además doctor reporta que el store no registra los átomos de desk/atoms/branches ni la tarea ('Not tracked yet') y que .sldb/core/ no está en .gitignore.
