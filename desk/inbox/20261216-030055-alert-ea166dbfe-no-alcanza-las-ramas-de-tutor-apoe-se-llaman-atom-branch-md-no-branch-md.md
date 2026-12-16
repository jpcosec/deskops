---
sldb:
  by: agent
  at: '2026-12-16T09:00:49Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: alert
# e.g., other_repo
sender_project: tutor_apoe
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-16T03:00:55'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-16T06:00:49'
# why the note was acknowledged; empty when no reason was given
ack_reason: 'No es de deskops: el .sldb/store.yaml de tutor_apoe declara las 47 ramas
  desk/atoms/branches/atom-branch-*.md con ''model: AtomDoc'' (líneas ~250 en adelante),
  agregadas por el commit propio da8acb1 del 2026-11-15. sldb las valida como AtomDoc
  porque así están declaradas, y por eso ''Invalid documents (not written)''. Arreglo
  en tutor_apoe: sacar esas rutas del include de AtomDoc y declararlas bajo el modelo
  de rama que usen (el de knowledge_models, que además falta registrar: el aviso model-missing
  de KnowledgeAtomDoc). deskops no decide el modelo por node_type: el include del
  store manda.'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# ea166dbfe no alcanza: las ramas de tutor_apoe se llaman atom-branch-*.md, no branch-*.md

_Describe the incoming message with enough evidence to triage._

Probado el 2026-12-16 con deskops editable en ea166dbfe (tutor_apoe dev d7cd14e, worktree desechable, nada aplicado en dev). Bien: tag-namespaces.yaml ya no se borra. Sigue fallando: 'deskops desk update --apply' termina con exit 1 y 'Invalid documents (not written): 47 document(s)'; los 47 son desk/atoms/branches/atom-branch-*.md (p. ej. atom-branch-apos-synthesis-faq.md, id: branch-apos-synthesis-faq, node_type: branch, parent_id). Empiezan con 'atom-', así que el filtro por prefijo atom-/crossroad-/proto- los sigue tratando como AtomDoc ('atom id must follow slug convention atom-<slug>', five_wh_one_plus). Las otras 12 ramas sí se llaman branch-*.md. Propuesta: decidir por el id o node_type del frontmatter (o por el include de .sldb/store.yaml, que no registra AtomDoc en desk/atoms/branches/), no por el nombre del archivo; renombrarlos a mano en tutor_apoe no corresponde (desk/ se gobierna con deskops). Además el log muestra 'build/model-missing: KnowledgeAtomDoc ... knowledge_models' (aviso, no bloquea).
