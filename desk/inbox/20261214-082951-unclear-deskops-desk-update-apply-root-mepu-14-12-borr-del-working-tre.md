---
sldb:
  by: agent
  at: '2026-12-14T12:50:40Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: mepu_ocs_dev
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-14T08:29:51'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-14T09:50:39'
# why the note was acknowledged; empty when no reason was given
ack_reason: 'Es la migración prevista: desk update --apply mueve desk/atoms/tag-namespaces.yaml
  a .sldb/store.yaml (tag_namespaces) y borra el archivo. Faltaba decirlo: desde 19a5ecc1f
  lo anuncia y pide commitear el borrado. En mepu, el archivo restaurado se vuelve
  a mover en el próximo update: commitear el borrado.'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# deskops desk update --apply --root . (MEPU, 14-12) borró del working tre

_Describe the incoming message with enough evidence to triage._

deskops desk update --apply --root . (MEPU, 14-12) borró del working tree desk/atoms/tag-namespaces.yaml, que está commiteado y es el registro de namespaces de etiquetas, al reconciliar una nota del inbox que se había borrado a mano. Tuve que restaurarlo con git restore. Esperado: que update solo quite el tracking de lo que falta, sin borrar archivos versionados.
