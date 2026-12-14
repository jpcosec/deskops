---
sldb:
  by: agent
  at: '2026-12-14T02:36:17Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: graph_ui
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-13T23:35:32'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-13T23:36:16'
# why the note was acknowledged; empty when no reason was given
ack_reason: 'Pasa a tarea: init siembra el paquete con install_package y deja de enlazar
  el store dueño'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# el enlace al store dueño para importar modelos arrastra sus documentos a los consumidores

_Describe the incoming message with enough evidence to triage._

Encontrado en graph_ui (e8-93). init_local_store enlaza el store dueño del checkout editable de deskops solo para importar modelos (deskops/ops/bootstrap.py: _deskops_owner_store / _ensure_owner_link). Pero ese mismo enlace es el que siguen los consumidores con include_linked=True al listar documentos: un store sembrado desde un checkout editable arrastra los documentos del dueño (el .sldb real de sldb, el de pron archivado y sus enlaces) a cualquier vista que siga enlaces. En graph_ui, las e2e de edición y de alta de AtomDoc cargaban stores reales del workspace, tardaban más de 15 s y una reaplicación de campo daba 409. graph_ui ahora aísla las fixtures, pero el problema es general: la herencia de modelos y la inclusión de documentos son la misma relación. Pedido: que el enlace de herencia de modelos no sea seguido como enlace de documentos (otro tipo de link, o una marca que include_linked respete), o que init_local_store no lo cree como enlace de documentos.
