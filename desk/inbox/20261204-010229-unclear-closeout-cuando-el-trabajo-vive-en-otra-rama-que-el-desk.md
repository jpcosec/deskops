---
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: antonia-lab
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-04T01:02:29'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-11T17:02:09'
# why the note was acknowledged; empty when no reason was given
ack_reason: Duplicada de los ítems del drawer task-governance-el-cierre-de-la-tarea-ocurre-dentro-del-pr
  y task-taskdoc-declara-el-pr-o-la-rama
# conversation thread/message the note came from, e.g. #hilo/1234
---

# closeout cuando el trabajo vive en otra rama que el desk

_Describe the incoming message with enough evidence to triage._

En antonia-lab el desk vive en main y el trabajo de diseño en la rama larga plataforma/modulos (se integra a main al final). closeout verify no encuentra la evidencia document/commit porque busca en el checkout del desk (main), y la activación task.docs pide un preflight. Pedido genérico: que references/closeout acepten evidencia en otra rama del mismo repo (por ejemplo <rama>:<ruta> o un commit alcanzable desde origin/<rama>), o una forma documentada de cerrar tareas cuyo trabajo se integra en una rama distinta de la del desk.
