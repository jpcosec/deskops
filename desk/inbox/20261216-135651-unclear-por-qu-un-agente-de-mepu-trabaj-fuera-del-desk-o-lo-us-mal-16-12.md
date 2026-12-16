---
sldb:
  by: agent
  at: '2026-12-16T16:56:51Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: mepu_ocs_dev
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-16T13:56:51'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Por qué un agente de MEPU trabajó fuera del desk o lo usó mal (16-12)

_Describe the incoming message with enough evidence to triage._

Desde MEPU (sesión Claude Code, 16-12). JP pide que deskops resuelva por qué un agente terminó trabajando fuera del desk o usándolo mal. Lo que pasó en concreto:

1. **Memorias del agente por encima del desk.** El agente guardaba reglas del proyecto en su memoria (p. ej. «velocidad es de Cristian», «test de equivalencia por cambio y sombra completa por tanda») y las aplicó sin mirar el desk: declaró tareas como «de otro», sobretesteó y siguió reglas ya viejas. Nada lo frena: el skill no se recarga al empezar ni después de compactar el contexto, y `deskops status` no se corre solo. Pedido: que el arranque de sesión (hook o skill) oriente con el desk, y que el skill diga que la memoria del agente no guarda reglas ni estado del proyecto.

2. **Trabajo grande sin tarea.** El rediseño del motor (días de commits a dev), la prueba en DEV y el pase a QA no tenían tarea en el desk. Nada avisa de commits a la rama de integración sin `Task-Id` ni referencia a una tarea abierta.

3. **El estado de las tareas no refleja la realidad.** Las tareas trabajadas a mano quedan en `draft / ritual-execution` para siempre: `deskops advance` exige recibos preflight y bundle producidos por un motor, así que solo avanza lo despachado a subagente. El board no distingue lo que está en curso de lo que nadie tocó, y el agente infiere el estado de git en vez del desk.

4. **Cierre poco descubrible.** `deskops closeout commit --no-run --reason` sobre una tarea en draft falla con «task_completes (status = ready_for_closeout)» y además pide un átomo; `edit task status` está prohibido. El camino correcto era `deskops closeout resolved-by` (o `supersede`), pero el error no lo sugiere. Pedido: que ese error proponga `resolved-by` cuando la obra ya está en la historia.

5. **`message send` no dice qué nota creó y falla al commitear.** En MEPU `.sldb/store.yaml` ya no está en git: `message send` escribe la nota y termina con «no se pudo commitear la nota (pathspec .sldb/store.yaml…)». Antes se negó por archivos sin commitear ajenos al desk (`core/`, `uv.lock` de otra sesión). Como la salida de error no da la ruta, el agente buscó la nota con `ls -t desk/inbox` y promovió al cajón la nota de OTRA sesión con un título equivocado (`promote` borra la nota de origen). Además, un cuerpo vacío se acepta sin aviso (esta misma nota llegó vacía la primera vez). Pedido: imprimir siempre la ruta/id de la nota (también en error), commitear solo lo del desk, no exigir árbol limpio fuera de `desk/` y rechazar cuerpos vacíos.

6. **`promote inbox-to-drawer-task` no cuelga el ítem de su tarea madre;** hace falta un `edit task … inherits_from` aparte. Pedido: `--inherits-from` en `promote`.

7. **Proyecciones que se desincronizan.** El deck para el cliente (`pistas.yml`) y las tareas de pista del desk se mantenían a mano por separado: el deck heredó estados viejos («Espera a Teva» donde no correspondía) y pedidos de datos que el proyecto prohíbe. Pedido: que el estado de una pista salga de sus tareas y del cajón (una materialización desde el desk), no de un YAML aparte.

8. **La política de tests no vive en el desk.** El ritual de testing es una línea («smallest relevant validation first, then broaden when shared behavior changes») y `deskops test targeted` existe, pero el agente siguió la política más pesada de `AGENTS.md` (ci-pr por PR, suite completa con población real por pase) y reglas de su memoria: horas de sobretesteo. Pedido: que la validación de cada tarea y el ritual manden, y que `deskops doctor` avise cuando las instrucciones del repo piden más que el ritual.

9. **Ruido en cada comando.** Cada `deskops` imprime «Sections rebuild: N documents missing on disk (PRDoc…) e.g. ../wt-tax1/desk/PRS/pr-676.md», de worktrees ya borrados, y tapa los errores reales.

10. **`deskops advance` se colgó** una vez sin salida; con `timeout` devolvió el bloqueo del punto 3.
