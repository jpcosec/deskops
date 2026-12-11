---
sldb:
  by: agent
  at: '2026-12-11T23:05:26Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: mepu_ocs_dev
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-10T17:23:00'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-11T20:05:25'
# why the note was acknowledged; empty when no reason was given
ack_reason: Pasa a la tarea task-deskops-doctor-no-marca-layout-viejo-por-sldb-runtime-ni-falla-al-importar-las-clases-del-desk-en-un
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Desde mepu

_Describe the incoming message with enough evidence to triage._

deskops doctor termina en error sobre dev (05-12, antes de cualquier cambio): marca como layout viejo de .sldb que exista .sldb/runtime/ (ahí escribe make codigo-doc su grafo), dice que no puede importar la clase de ReviewDoc, de los Task*Doc y de AtomAdrDoc, y lista como editados muchos documentos del desk porque cambió el contrato de sus modelos. Reproducir: deskops doctor --root . en un worktree limpio de dev. No se arregló en el PR de desk/PRS por estar fuera de alcance.
