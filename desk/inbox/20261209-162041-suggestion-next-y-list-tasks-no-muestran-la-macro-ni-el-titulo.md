---
# unclear | suggestion
kind: suggestion
# e.g., other_repo
sender_project: antonia-lab
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-09T16:20:41'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-11T20:05:21'
# why the note was acknowledged; empty when no reason was given
ack_reason: Pasa a la tarea task-deskops-next-nombra-las-dependencias-abiertas-y-deskops-list-tasks-muestra-titulo-y-depends-on
# conversation thread/message the note came from, e.g. #hilo/1234
---

# next y list tasks no muestran la macro ni el titulo

_Describe the incoming message with enough evidence to triage._

Visto en antonia-lab al armar un plan con macrotareas task.aggregate (2026-12-09). (1) deskops next <microtarea> sobre una tarea cuya macro anterior sigue abierta dice que la bloquea la regla de activacion por recibos, pero no nombra la dependencia sin cerrar; quien lee no ve que el orden entre macros es lo que la frena. Pedido: que next liste las dependencias abiertas por id y titulo. (2) deskops list tasks imprime id, estado y nodo; sin titulo ni depends_on no se puede leer un plan de macros y microtareas. Pedido: columna de titulo y una vista en arbol macro -> microtareas (o --format con depends_on).
