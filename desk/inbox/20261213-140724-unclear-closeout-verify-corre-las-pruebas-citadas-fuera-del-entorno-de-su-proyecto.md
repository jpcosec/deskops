---
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: antonia-lab
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-13T14:07:24'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-14T17:48:14'
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# closeout verify corre las pruebas citadas fuera del entorno de su proyecto

_Describe the incoming message with enough evidence to triage._

closeout verify corre cada prueba citada con el Python de deskops (uv tool), no con el entorno del proyecto o del módulo dueño. Una prueba que necesita una dependencia del módulo (p. ej. hypothesis, o el paquete del propio módulo) siempre sale tests_failed aunque pase en su entorno (make test del módulo). Reproducir: un repo con un subproyecto uv que declara hypothesis como dependencia de desarrollo, una prueba que importa hypothesis, citarla en references y correr deskops closeout verify. Pedido: correr la prueba con el entorno del subproyecto que la contiene (uv run --project <dir más cercano con pyproject.toml>) o permitir declarar el comando de prueba por tarea.
