---
sldb:
  by: agent
  at: '2026-12-25T05:37:23Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: deskops
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-25T02:37:14'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
conversation_ref: antonia-lab/diseno/HUECOS-DESKOPS.md
---

# Huecos de deskops para el flujo Polylith (antonia-lab, desde el acta 25)

_Describe the incoming message with enough evidence to triage._

# Huecos de `deskops` detectados desde el acta 25

Nota técnica para el repositorio de `deskops`: capacidades del flujo propuesto para Polylith que `deskops` no puede expresar hoy, con la evidencia verificada en `/mnt/ssd/herramientas/deskops/`.

1. **Grafo de ciclo de vida fijo y sin ramificación.**
   - Hoy existen tres nodos (`ritual-execution`, `ritual-testing`, `ritual-closeout`) con una sola arista saliente por ritual, reescritos por `desk update --apply` (`docs/workflow-policy-reference.md:189-193`); volver de pruebas a ejecución es `manual: true` (`desk/lifecycle/testing-task_returns_to_execution.md:10`).
   - Qué falta: bifurcar tras la verificación/absorción entre cerrar lo aprobado, devolver unidades con fallos o escalar preguntas de diseño pendientes.

2. **Cierre atómico todo-o-nada frente a absorción parcial y entrega retenida con preguntas.**
   - Hoy cada tarea cerrada exige un único commit atómico mediante `deskops closeout commit`, `closeout supersede` o `closeout retire` (`docs/workflow-policy-reference.md:38,349`, `desk/roles/deskops-executor.md:101`).
   - Qué falta: representar una absorción parcial de un worktree (integrar unas unidades, devolver otras con informe) y una entrega retenida con preguntas pendientes y cero unidades absorbidas.

3. **Marca de diseño verificable y recibos de revisión aún sin comando.**
   - Las reglas de activación (`rule-activation-<type>`) evalúan `ReviewDoc` con `anchor_state = "intact"` antes de entrar a `ritual-execution`, pero `reproduction`, `goldens` y `owner` no tienen todavía comando emisor (`docs/workflow-policy-reference.md:93-105`), en tensión con `desk/rituals/execution.md:41-43`, que ya menciona `deskops review record --kind reproduction|goldens|owner`.
   - Qué falta: un recibo/gate configurable que ate la aprobación de una declaración o manifest a su contenido y bloquee su edición por el implementador una vez aprobado. (Los `rule-activation-<type>` se evalúan *antes* de ejecutar, no sobre el diff posterior.)

4. **Vocabulario de evidencia cerrado, `validation` no ejecutable y reglas sin cuantificadores sobre listas.**
   - `closeout verify` solo admite los tipos `tests`, `commit`, `atom`, `materialization`, `document`, `external` y `goldens` (`docs/workflow-policy-reference.md:113-127`); los tipos desconocidos generan la alerta `unknown_closeout_evidence`. Además, el lenguaje de reglas no cuantifica sobre los elementos de una lista (`docs/workflow-policy-reference.md:183`).
   - `RitualDoc.validation` es prosa descriptiva: `deskops` no ejecuta comandos arbitrarios solo porque figuren allí (`deskops/models/ritual.py:40-43`).
   - Qué falta: productores enchufables para evidencia de verificación estructural (`poly` / generador) e informe de absorción.

5. **Ruta de pruebas incompatible con Polylith (`tests/` frente a `test/`).**
   - El gate `tests` de `closeout verify` solo cuenta archivos `.py` bajo un directorio `tests/` en plural o declarados en `files` (`docs/workflow-policy-reference.md:133`).
   - Polylith coloca las pruebas de cada brick en `test/` en singular (`components/<brick>/test/` y `bases/<brick>/test/`).
   - Qué falta: admitir `test/` singular o declarar la ruta de pruebas en el contrato del repositorio sin envolver cada brick en un archivo puente.

6. **Ausencia de encierro operativo en `RoleDoc`.**
   - `RoleDoc` (`deskops/models/role.py:25-36`) declara modelo, `tools`, prompt y contexto, pero no rutas escribibles, bloqueo de red ni límites de recursos.
   - Cuando un rol incluye `bash`, las restricciones de no editar código o archivos viven solo en prosa (`desk/roles/deskops-tester.md:45-48`, `desk/roles/deskops-supervisor.md:47-49`).
   - Qué falta: expresar opcionalmente el confinamiento del entorno de ejecución (o enlazarlo al perfil de runtime que ejecuta al agente).

7. **Rituales periódicos sin tarea y orquestación de concilio multi-modelo.**
   - `RitualDoc` impulsa `deskops next` sobre tareas que avanzan por el grafo del lifecycle (`docs/workflow-policy-reference.md:191`, `deskops/models/ritual.py:30-39`); no hay soporte nativo para rituales periódicos sin tarea (diseño previo, ciclo de cambio de seis pasos, concilio).
   - El contrato de despacho de `deskops-supervisor` solo orquesta pares `executor`/`tester` (`desk/roles/deskops-supervisor.md:71-73`), no rondas ciegas independientes seguidas de ronda cruzada ni convergencia de borradores.

8. **Comparación de deuda heredada contra la rama principal (condicionada a decisión abierta).**
   - Los gates actuales de `closeout` verifican recibos de la tarea individual (`docs/workflow-policy-reference.md:113-125`), sin modelo para comparar infracciones nuevas frente a una línea base de la rama principal.
   - Nota: solo aplicaría si el dueño decide la opción de lista decreciente en vez de corrección total desde el corte (sigue abierto).
