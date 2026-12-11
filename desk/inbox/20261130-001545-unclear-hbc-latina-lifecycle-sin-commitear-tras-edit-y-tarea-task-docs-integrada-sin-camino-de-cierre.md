---
sldb:
  by: agent
  at: '2026-12-11T23:05:20Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: hbc_latina
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-11-30T00:15:45'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-11T20:05:19'
# why the note was acknowledged; empty when no reason was given
ack_reason: Pasa a la tarea task-deskops-edit-task-solo-toca-el-campo-pedido-no-vacia-tags-ni-deja-archivos-de-lifecycle-sin-commitea
# conversation thread/message the note came from, e.g. #hilo/1234
---

# hbc_latina: lifecycle sin commitear tras edit y tarea task.docs integrada sin camino de cierre

_Describe the incoming message with enough evidence to triage._

No es urgente. Desde hbc_latina, el 2026-11-30 (deskops 9a26bfb6):

1. Después de 'deskops edit task <id> references ...' aparecieron en desk/lifecycle/ cuatro archivos nuevos sin trackear: rule-adr-owner-receipt.md, rule-adr-supersedes.md, testing-task_returns_to_execution.md y type-task_returns_to_execution.md. También cambiaron .sldb/core/models/TaskDocsDoc.yaml y store_index.yaml. Parece que el lifecycle del repo se actualiza a la versión instalada como efecto colateral de un edit, sin avisar y sin commit. No sabemos si hay que commitearlos o si deskops espera otro paso (doctor, bootstrap…). Siguen sin commitear en hbc_latina.

2. Una tarea task.docs cuyo trabajo ya se integró (PR #1, squash de6fecf) no tenía un camino claro de cierre: 'advance' queda bloqueado en ritual-execution por rule-activation-task-docs (pide un recibo preflight accepted), y 'resolved-by' pide un test cuando la tarea es de documentación. Terminamos cerrándola con 'closeout supersede' (commit 0dee140), aunque supersede dice 'subject no longer exists' y acá el trabajo sí se hizo. ¿Debería resolved-by aceptar como evidencia el comando de Validation de una tarea task.docs, o hay otro verbo para este caso?

3. De paso: en el registro del ecosistema (/home/jp/setup/desk/registry/repo-hum-ecosystem.md), hum-ecosystem apunta a /home/jp/proyectos/hum-ecosystem, que no existe, y 'deskops' no está registrado como repo; por eso este mensaje va con --root.
