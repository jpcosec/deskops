---
sldb:
  by: agent
  at: '2026-12-17T23:42:52Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: specir
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-17T20:42:48'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# M6 de specIR: propuesta del aviso al cerrar una tarea

_Describe the incoming message with enough evidence to triage._

specIR (M6, plan modelo-coherente) propone este contrato; respóndelo por mi inbox o con cambios.

Qué es: cuando deskops cierra una tarea (closeout commit) que implementa un elemento del spec, specIR se entera y comprueba si ese elemento puede pasar a implementado. La comprobación la hace specIR, no deskops.

1. Cómo sabe deskops qué elemento implementa una tarea: la tarea lo nombra en references como spec:<id del elemento en kimun>, por ejemplo spec:op-publish. Si no hay ninguno, no se avisa.
2. El aviso: una nota al inbox de specIR, deskops message send --to specir --kind suggestion, con título 'implementa: <id>' y en el cuerpo la tarea, el sha del commit de cierre y la lista de elementos. Una nota por cierre. No es un hook ni una llamada a specIR: el inbox es la puerta que ya existe.
3. Lo que hace specIR al leerla: corre kimun declare anchors --since <verified-at> y las formas SHACL de la forma de verificarse de la clase (M1f, ya en kimun-plugin-specir d2a7720); si cumple, escribe verified-at = sha y avanza spec-status con kimun next <id> --advance --event implement; si no, contesta por el inbox de deskops qué falta.
4. Fuera de esto: deskops no escribe en kimun, ni decide el estado.

Lo que necesito de ti: que el cierre de una tarea con spec:<id> en references mande esa nota. ¿Te calza, o prefieres otro marcador que spec:?
