# Qué puede juzgar Jev en el workflow de deskops

Levantamiento pedido por JP el 20-11 (nota de Governance 20261120-194010). Solo análisis: no hay código ni
llamadas a la API. La tolerancia al error de cada punto la decide JP con estas cifras a la vista.

## Las tres preguntas de TypeSafe

Leído en docs.typesafe.ai (choice, noul, score, confidence) el 2026-12-18.

| Primitiva | Devuelve | Para |
|---|---|---|
| **Choice** | `choice`, `probabilities` (suman 1), `confidence` | una opción de un conjunto (hasta 255) |
| **Noul** | `noul`: probabilidad de "sí", sin `confidence` | si una condición se cumple |
| **Score** | `score` (media ponderada de niveles), `probabilities`, `confidence`, `legend` | grado en 2 a 10 niveles descritos |

Cada pregunta recibe `state` (el dato), `instructions` (el juicio) y `criteria` (las respuestas posibles).
Las preguntas sobre el mismo estado van juntas y corren en paralelo.

**Calibración.** Las docs no dicen que las probabilidades estén calibradas. Dicen que los umbrales dependen
del dominio y se prueban con datos propios. Proponen tres tramos: actuar si la probabilidad es alta, pedir
revisión si es media y derivar a una persona si es baja. Para Noul el punto de partida es 0,7 y 0,3. En
Choice el umbral se pone sobre la probabilidad de la opción que se va a ejecutar.

## Con qué se calibra: el historial del desk

El desk ya guarda decisiones tomadas con su resultado. Cada una sirve como ejemplo etiquetado:

- **Disposiciones de revisiones:** unas 1360 `accepted` o `rejected` desde noviembre, con su razón, en
  `desk/reviews` (a través del historial de git).
- **Retiros:** 275 filas en `desk/retirements.jsonl`, con razón y referencia. Incluye las 29 pills que hoy
  se clasificaron como cubiertas por un átomo, nueva o obsoleta.
- **Notas del inbox:** unos 211 commits desde noviembre, con el `ack` y su motivo.
- **Cierres:** cada `closeout` lleva su modo y su razón en los trailers.

Calibrar un punto es correr la pregunta sobre ese historial y elegir los umbrales que dan la tasa de error
que JP acepte.

## Los puntos de juicio

| # | Punto | Hoy juzga | Pregunta | Estado | Etiquetas para calibrar | Tramos |
|---|---|---|---|---|---|---|
| 1 | **Triaje de una nota del inbox** | el agente de turno | Choice: `tarea` (es trabajo) / `ack` (no es trabajo) / `reenviar` (es de otro repo) / `decide JP` / `ninguna` | texto de la nota, `kind`, repo, títulos de tareas abiertas | acks con motivo y tareas creadas con `references` a la nota | alto: proponer la acción; medio: proponer y esperar; bajo o `decide JP`: a JP |
| 2 | **Clase de una nota** al enviarla | quien la manda | Choice: `unclear` / `suggestion` / `alert` | texto de la nota | `kind` de las notas enviadas | alto: corregir el kind; si no, dejarlo |
| 3 | **Vínculo PR–tarea** sin `Task-Id` | nadie | Choice sobre las tareas abiertas, más `ninguna` | `change` del PRDoc y diff resumido; goal de cada tarea | PRs con `Task-Id` (el vínculo ya conocido) | alto: sugerir `origin`; si no, nada |
| 4 | **¿Se cumplió el `done_when`?** | el ejecutor (se autoevalúa) | un Noul por criterio: "la evidencia muestra X" | `done_when`, mensaje del commit, salida de la validación | cierres aceptados contra tareas reabiertas o corregidas después | ≥0,7 nada; 0,3–0,7 alerta en `closeout verify`; ≤0,3 alerta fuerte. **Nunca bloquea**: la evidencia declarada sigue siendo la compuerta |
| 5 | **Camino liviano o completo** (tipo de tarea, ¿lleva PR?) | quien crea la tarea | Choice sobre los tipos declarados (`task.code`, `task.docs`, `task.decision`...) | título, goal y scope | `task_type` de las tareas cerradas sin cambio de tipo | alto: sugerir el tipo al crear; si no, preguntar |
| 6 | **Riesgo de un cambio** | nadie | Score de 4 niveles: solo desk / docs / código con tests / modelos o datos compartidos (federación) | diff resumido y archivos tocados | cambios que rompieron consumidores (MIGRATE, reverts) | alto riesgo: pedir revisión de persona y avisar a los consumidores |
| 7 | **Ambigüedades del preflight** | el agente que dispone, a mano | un Noul por ambigüedad: "el ejecutor tendría que inventar esto para avanzar" | la tarea y el texto de la ambigüedad | disposiciones con razón: las ambigüedades que llevaron a reescribir la tarea contra las ignoradas | ≥0,7 reescribir la tarea; ≤0,3 descartar; en medio, que lo vea el que dispone. El preflight en sí sigue siendo un agente: Jev no reformula, solo filtra |
| 8 | **Salida de una pill** (`exit`) | quien la crea | Choice: `code` / `atom` / `delete` | texto de la pill | las 29 clasificadas hoy y los retiros con `--ref` | alto: proponer el exit |
| 9 | **¿Un átomo ya dice lo que dice la pill?** | un agente Sonnet (hoy, a mano) | primero recuperar candidatos con `sldb find`, después Noul por candidato: "el átomo enuncia la misma regla" | pill y átomo | las 18 equivalencias de hoy | ≥0,7 retirar con `--ref` a ese átomo; si no, átomo nuevo |
| 10 | **¿Un comentario quedó resuelto?** | quien lo resuelve | Noul: "el cambio responde al comentario" | comentario, cita y diff de la sección | comentarios `resolved` con su commit | alto: proponer resolverlo |

## Lo que no conviene pasarle a Jev

- **Las compuertas del ciclo de vida.** La evidencia declarada se verifica de forma exacta en `closeout
  verify`, y los modelos y reglas ya los valida sldb. Esos son juicios de código, no de sentido común.
- **Las decisiones de JP** (ADRs, decisiones livianas, preguntas HITL). Jev puede ordenarlas o resumirlas
  (Score de urgencia), pero no decidirlas.
- **Generar texto:** la reformulación del preflight, el brief y el átomo los escribe un agente. Jev elige
  entre opciones ya escritas.

## Orden sugerido para probar

1. **El 7 (ambigüedades del preflight) y el 9 (pill contra átomo).** Son los que hoy hago a mano en cada
   tarea y tienen etiquetas de sobra. Se miden contra lo ya dispuesto sin tocar el flujo.
2. **El 1 (triaje del inbox).** Es el de más volumen entre repos y tiene 211 casos con motivo.
3. **El 4 (`done_when`), solo como alerta.** Requiere que JP decida cuánto falso positivo tolera.
