---
sldb:
  by: agent
  at: '2026-12-14T15:00:35Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: alert
# e.g., other_repo
sender_project: antonia-lab
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-14T11:49:17'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-14T12:00:34'
# why the note was acknowledged; empty when no reason was given
ack_reason: Pasa a tarea task-desk-update-apply-no-falla-cuando-el-indice-sigue-documentos-borrados-en-git
# conversation thread/message the note came from, e.g. #hilo/1234
---

# desk update --apply falla si el indice sigue un inbox borrado en git

_Describe the incoming message with enough evidence to triage._

En antonia-lab (dev d5ea579b retiro 25 notas de desk/inbox), 'deskops desk update --apply' sale 1 en 'Updating the InboxNoteDoc contract...' con FileNotFoundError sobre desk/inbox/20261208-142227-suggestion-llm-fija-su-tenant-desde-el-entorno.md. El mismo update reporta 'Stale document hashes ... (missing)' para esas notas: deberia dejar de seguir los documentos ausentes antes de re-extraer el contrato del modelo. Reproducible: dos corridas seguidas fallan igual. doctor queda con 19 'Tracked document is gone'.
