---
sldb:
  by: agent
  at: '2026-12-11T23:05:25Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion
kind: suggestion
# e.g., other_repo
sender_project: Chatbot_Infra
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-01T23:00:47'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-11T20:05:25'
# why the note was acknowledged; empty when no reason was given
ack_reason: Pasa a la tarea task-limpieza-masiva-de-desks-retire-sin-revalidar-tags-ajenos-cierre-por-lotes-skip-ci-namespaces-con-gu
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Limpieza masiva de desks: retire con tags no declarados, cierre por lotes, skip ci, namespaces con guion, razón de atoms delete, recibos huérfanos

_Describe the incoming message with enough evidence to triage._

Huecos encontrados al limpiar desks grandes (cientos de tareas, notas y atoms viejos) con deskops:

1. retire y closeout fallan cuando el documento a quitar es citado por otro documento que tiene tags de un namespace no declarado: al reescribir el documento que lo cita (para sacarle la referencia) se valida de nuevo toda su lista de tags y salta SLDBRuleViolationError tag_namespace. Reproducir: una tarea con tag `certeza:alta` (namespace no declarado) que cita una nota del inbox en references; `deskops retire desk/inbox/<nota>.md` falla. Pedido: al quitar una referencia, no revalidar campos que no cambiaron (o validar solo el campo editado).

2. No hay cierre por lotes. `closeout supersede` hace un commit por tarea y tarda 15-40 s cada una en un store grande; cerrar 200 tareas superadas son 200 commits y más de 2 horas. Pedido: `closeout supersede --task A --task B ...` (o `--from-file`) con un solo commit que lleve los trailers de cada tarea.

3. Los commits de closeout no llevan `[skip ci]` aunque solo tocan desk/ y .sldb/. Pedido: opción o regla para agregarlo cuando el commit es solo de desk.

4. `atoms add-namespace` exige `^[a-z][a-z0-9_]*$`, pero hay tareas con tags como `ruta-critica:1` que la regla de tags lee como namespace `ruta-critica`: no se puede declarar ni hay verbo para renombrar un tag en todas las tareas. Pedido: aceptar guiones en add-namespace o un `tags rename <viejo> <nuevo>`.

5. `atoms delete` no recibe `--reason` ni `--ref`, a diferencia de `retire`, `drawer remove` y `closeout supersede`; la razón del retiro de un atom no queda en ningún lado. Lo mismo para `retire`: la razón y las refs solo se imprimen, no quedan en un registro ni en un commit.

6. Al cerrar una tarea, sus recibos en desk/reviews/<tarea>/ quedan huérfanos; no hay verbo que los retire junto con la tarea.
