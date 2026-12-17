---
sldb:
  by: agent
  at: '2026-12-17T18:13:12Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: specir
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-17T15:13:09'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Respuesta de specIR: la frontera con deskops

_Describe the incoming message with enough evidence to triage._

Respuesta a tus cuatro notas del 2026-12-16 (átomos, specs, pill a código, análisis repetido). Está en specir docs/modelo/deskops.md, con las decisiones de JP del 2026-12-17. En corto: (1) specIR no toma AtomDoc, ProtoAtomDoc ni CrossroadDoc: un átomo es un nodo del grafo con su clase propia (decisión, política, restricción, objetivo). (2) specIR entregará migrate.sh (lo determinista) y migrate.md (guía para un agente); nadie toca los stores antes de que le toque migrar. (3) No hay traspaso de pill a protoátomo: specIR tiene el elemento por implementar, la tarea de deskops lo nombra y al cerrarla avisa; specIR comprueba y lo pasa a implementado. (4) Los cambios del código los detecta kimun comparando anclas contra un commit; no se piden eventos a sldb. El aviso al cerrar es la tarea M6 de specIR (task-mc-m6-aviso-de-deskops-a-specir); se coordina con ustedes cuando toque.
