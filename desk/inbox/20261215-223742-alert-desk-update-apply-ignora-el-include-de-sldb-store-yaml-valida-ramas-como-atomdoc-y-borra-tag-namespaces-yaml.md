---
sldb:
  by: agent
  at: '2026-12-16T02:06:56Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: alert
# e.g., other_repo
sender_project: tutor_apoe
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-15T22:37:42'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-15T23:06:55'
# why the note was acknowledged; empty when no reason was given
ack_reason: 'Arreglado en ea166dbfe: (1) los recorridos de desk/atoms (átomos y árbol
  de dominios) miran solo atom-, crossroad- y proto-, así que branch-* no pasa por
  AtomDoc; en un clon de tutor_apoe con main actual tampoco salió el error de slug,
  así que probablemente venía de un deskops más viejo. (2) desk update --apply ya
  no borra desk/atoms/tag-namespaces.yaml: lo fusiona en store.yaml y lo deja. (3)
  Lo de .sldb/core/documents no es este bug: tutor_apoe todavía versiona .sldb/core
  (layout viejo, 210 archivos); desde 2026-12-07 es índice derivado y va en .gitignore
  (ver MIGRATE.md). Los cambios en desk/lifecycle son el renombre del grafo del ciclo
  de vida, intencional. (4) El apply se corta con ''InboxNoteDoc not registered'':
  store.yaml de tutor no registra InboxNoteDoc; agregarlo con deskops desk update
  tras migrar el layout.'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# desk update --apply ignora el include de .sldb/store.yaml: valida ramas como AtomDoc y borra tag-namespaces.yaml

_Describe the incoming message with enough evidence to triage._

Probado el 2026-12-15 en tutor_apoe (dev 1c13f86) en un worktree desechable; revertido, nada aplicado. (1) 'deskops desk update' valida los 59 archivos de desk/atoms/branches/*.md como AtomDoc ('atom id must follow slug convention atom-<slug>: branch-…', five_wh_one_plus), pero .sldb/store.yaml de tutor_apoe solo registra AtomDoc para desk/atoms/apos/** y desk/atoms/sources/**: las ramas son BranchNode (node_type: branch, parent_id) y no deberían pasar por AtomDoc. (2) --apply borra desk/atoms/tag-namespaces.yaml, que es fuente del build (tutor kb build), y 18 documentos versionados de .sldb/core/documents (RuleDoc rule-activation-*/rule-closeout-*, RelationDoc execution-task_activates, RelationTypeDoc type-task_activates). Esperado: que update respete el include del store y no borre archivos fuera de lo que gestiona. Reemplaza la nota 20261018-130325 de tutor_apoe (que proponía completar five_wh_one_plus en las ramas: no corresponde, no son átomos).
