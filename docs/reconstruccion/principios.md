# Principios del desk (decisiones de JP, 2026-12-16)

Siete principios que gobiernan el rediseño. Cada uno con lo que hay hoy y lo que falta.

## 1. Tres clases de documentos
- **Declaración:** declaran un workflow y no se borran mientras el workflow exista. Rituales (estados),
  transiciones, reglas, roles, perfiles de runtime, tipos de documento (§4), vistas, fichas de repo.
- **Ejecución:** documentan la ejecución de un workflow. Tareas, pills, notas del inbox, ítems del cajón,
  recibos de revisión, corridas, comentarios, preguntas a una persona, decisiones livianas (§5).
- **Generados o compuestos:** se calculan desde otros y nunca se editan a mano. Board, salida de las vistas,
  materializaciones, índices.

El conocimiento durable (átomos, specs, ADR que van a spec) no es de deskops: pasa a specIR
(`desk/drawer/plans/conocimiento-a-specir/`).

sldb ya distingue la autoridad de un documento (`__authority__`: `authored`, `generated`, `cache`…,
`sldb/docs/architecture/model-authoring.md`); la clase de documento puede declararse ahí o como rama del árbol
de tipos.

## 2. Todo documento de ejecución termina borrado; no hay legacy
- El último paso de un documento de ejecución es su borrado. Lo que no se borra es ruido.
- Lo que se borra se declara y queda rastreable en git: el commit que lo borra dice qué, por qué y con qué
  verbo. Por eso el desk son documentos versionados y no filas en una tabla.
- **Hoy no se cumple:**
  - 207 recibos de revisión siguen en `desk/reviews/` después de cerrar sus tareas.
  - Las corridas nunca se borran (570 de 629 quedaron "en curso" en los cinco desks).
  - Los ítems del cajón que se vuelven tarea quedan "para limpieza manual".
  - Hay estados y campos legacy: el modo de cierre `legacy-resolved`, `BoardDoc.tasks` ("legado"), los campos
    muertos `acknowledged_*` de la nota de inbox, la migración de estados viejos.
  - Nueve directorios vacíos de diseños retirados en `desk/` (`cli`, `faq`, `features`, `materializers`,
    `models`, `primitives`, `steps`, `__pycache__` y similares).
  - 98 átomos describen código y no son conocimiento.
- Se conserva lo que ya funciona: el commit de cierre borra la tarea; `message ack` borra la nota y anota la
  razón en `desk/retirements.jsonl`.
- Una migración (llevar un store al modelo nuevo) no es legacy: se corre y se borra lo viejo.

## 3. Declarar un tipo de documento declara sus hooks
- Cada tipo de documento declara qué pasa cuando un documento suyo aparece, cambia de estado o se borra.
- Ejemplo: llega una nota al inbox → un hook levanta una alerta; según la nota, abre una tarea para arreglar un
  bug o lanza un test o un lint.
- **Hoy** los hooks solo existen en las transiciones del ciclo de vida de la tarea, y solo corren cuando alguien
  llama a `deskops advance`. Faltan los hooks al crear y al borrar, y faltan para los demás tipos.
- Requiere de la plataforma el stream de eventos de escritura (capacidad 10 de [plataforma.md](plataforma.md)):
  sin eventos, nadie se entera de que llegó una nota.

## 4. Los documentos se tipan, y un tipo puede extender otro
- Ejemplo: una tarea de UI extiende la tarea normal con campos propios (pantalla, plantilla) y trae hooks por
  defecto (build, captura).
- **Hoy** existen tipos de tarea (`task.code`, `task.docs`, `task.refactor`…), pero son clases de Python, ningún
  repo declara los suyos, y ningún tipo trae campos extra ni hooks propios.
- sldb ya permite crear un modelo declarado como datos (`sldb.api.create_model`: campos, plantilla, semántica)
  y heredar campos (`__inherits__`); falta usarlo para que un repo declare sus tipos sin escribir Python.

## 5. Faltan documentos
- **Pregunta a una persona (HITL):** qué bloquea, la pregunta, la respuesta, quién y cuándo. Un repo consumidor
  la improvisó en `desk/hitl/`.
- **Decisión liviana:** una decisión de trabajo que no va al spec (a diferencia de un ADR). Es de ejecución: se
  borra, y lo que tenga de durable fluye a un átomo antes (§6).

## 6. Los pills fluyen al código y a los átomos
- Cuando la tarea que usó un pill se cierra, lo que el pill tenía de estable fluye al código (un test, un lint,
  una regla) o a un átomo, y el pill se borra (`atom-pills-end-as-atoms-docs-or-deletion`,
  `atom-task-closeout-checks-pill-knowledge-graduation`).
- **Hoy** solo hay una alerta al escribir; el uso de pills cayó a 0% de las tareas en diciembre.
- Con los átomos en specIR, el cómo se conversa con specIR (nota en su inbox, 2026-12-16).

## 7. El anclaje sirve para detectar mutaciones, no solo para documentar
- Un ancla (a código, a un trozo de texto o al contrato de una tarea) permite saber que lo anclado cambió.
- Usos: un recibo de revisión vence cuando cambia el contrato de la tarea (ya funciona con la huella del
  contrato y `anchor_state`); un pill, un átomo o un test anclado a una función se entera de que la función
  cambió; un comentario sabe que el texto que comenta se editó.
- El cambio de estado de un ancla (`intact` → `changed` o `lost`) es un evento que dispara los hooks del tipo
  de documento (§3): revisar de nuevo, correr el test, abrir una tarea de documentación.
- Por eso el anclaje es una capacidad que deskops necesita de la plataforma, aunque los átomos pasen a specIR.
