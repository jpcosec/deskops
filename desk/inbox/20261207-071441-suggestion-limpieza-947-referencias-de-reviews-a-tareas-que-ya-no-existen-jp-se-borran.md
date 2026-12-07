---
# unclear | suggestion
kind: suggestion
# e.g., other_repo
sender_project: kimun
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-07T07:14:41'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Limpieza: 947 referencias de reviews a tareas que ya no existen (JP: se borran)

_Describe the incoming message with enough evidence to triage._

Al leer el desk de deskops (07-12) aparecieron 947 aristas 'subject' de ReviewDoc que apuntan a tareas que ya no están en el store (sldb las lista en 'edges unresolved'), más 56 'references' de tareas que no apuntan a documentos. JP (2026-12-07): eso se tiene que borrar. Es limpieza de archivos de trabajo del desk de deskops, con su CLI (retire/closeout), por el agente del desk. La lista sale de 'sldb edges unresolved' en el checkout de deskops.
