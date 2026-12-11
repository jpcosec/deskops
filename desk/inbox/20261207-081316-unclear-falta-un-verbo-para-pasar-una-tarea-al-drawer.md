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
created_at: '2026-12-07T08:13:16'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-11T20:05:26'
# why the note was acknowledged; empty when no reason was given
ack_reason: Pasa a la tarea task-deskops-tiene-un-verbo-para-diferir-una-tarea-al-drawer-en-un-solo-commit-defer
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Falta un verbo para pasar una tarea al drawer

_Describe the incoming message with enough evidence to triage._

En MEPU (07-12), JP pidió que las tareas diferidas salgan de desk/tasks y vayan al drawer. deskops no tiene un verbo para eso. 'deskops closeout commit --no-run --reason ...' no cierra una tarea diferida: el gate de evidencia exige commit/document (o tests/atom) que una tarea diferida nunca tiene ('esta tarea declaró commit, document; encontré nada'). 'deskops closeout supersede' sí funciona (se salta los gates y acepta como --ref la ruta del ítem del drawer), pero su semántica es 'el tema ya no existe', no 'se difiere'. Para 26 tareas de MEPU se usó: 'deskops message send' (título, goal, scope y por qué se difiere) + 'deskops promote inbox-to-drawer-task <nota>' + 'deskops closeout supersede --task <id> --reason "diferida: pasa al drawer desk/drawer/tasks/<id>.md" --ref desk/drawer/tasks/<id>.md'. Además, supersede no lleva el ítem del drawer en su commit (queda sin seguimiento hasta un git add aparte), su commit no admite [skip ci] ni trailers, y deja 'alert: ... still referenced by' en las macros que dependen de la tarea. Propuesta: un verbo 'deskops defer task <id>' (o 'closeout defer') que mueva la tarea al drawer en un solo commit y saque o marque sus depends_on.
