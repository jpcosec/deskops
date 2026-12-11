---
sldb:
  by: agent
  at: '2026-12-11T20:02:06Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: deskops
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-01T04:53:46'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-11T17:02:06'
# why the note was acknowledged; empty when no reason was given
ack_reason: 'Es del grafo del proyecto y de las notaciones (sldb y specIR), no de
  deskops: en deskops basta declarar depends_on en el grafo del desk'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# graph: proyectar depends_on de tareas a un spec de diagrama

_Describe the incoming message with enough evidence to triage._

Pedido (desde un proyecto que usa deskops): proyectar el DAG de tareas del desk (nodos = tareas abiertas que cumplen un filtro por id, aristas = depends_on) a un spec de diagrama que sldb notations / specir rendericen. Reproductor: en un desk con dos tareas A y B donde B.depends_on = [A], 'deskops graph build' emite solo aristas 'references' (no aparece A→B), y 'sldb notations from-graph --snapshot <salida>' devuelve 0 nodos. Esperado: una vía (p. ej. 'deskops graph build --edges depends_on' compatible con from-graph, o 'deskops graph to-spec') que produzca el spec con la arista A→B.
