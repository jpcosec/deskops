# Spec recuperado desde los átomos y los docs (2026-12-16)

Este documento reconstruye el spec de deskops **desde su conocimiento** (los 260 átomos de `desk/atoms/` y los
docs de `docs/`), no desde el código. Complementa al resto de `docs/reconstruccion/`, que se sacó del código.
Sirve como material para escribir el spec de deskops con los modelos de specIR
(`desk/drawer/plans/conocimiento-a-specir/`).

Fuentes: dos lecturas completas en paralelo, cada una con su historia en git.
- Átomos de `workflow-model/` y `knowledge-model/` (103) más `knowledge-materialization-model.md`,
  `workflow-policy-reference.md`, `capas.md`, `atoms.md` y los tres YAML de rituales borrados.
- Átomos de la raíz (157) más `operator-manual.md`, `configuration.md`, `faq.md`, `quickstart.md`,
  `board-writers.md`, `sldb-templates.md` y `how-to-report.md`.

Los dos informes completos, con cada afirmación citada, quedan fuera de git (citan rutas privadas de otros
repos).

## 1. Qué son los átomos hoy

| | intención | decisión | describe el código | obsoleto | total |
|---|---|---|---|---|---|
| modelo (workflow y knowledge) | 75 | 8 | 15 | 5 | 103 |
| raíz | 46 | 14 | 83 | 14 | 157 |
| **total** | **121** | **22** | **98** | **19** | **260** |

Solo la mitad de los átomos es conocimiento durable. **83 de los 157 átomos de la raíz son notas de
implementación o de bugfix** (atadas a funciones, módulos o tests), escritas para pasar la compuerta de cierre
que pide `atom` o `materialization` como evidencia. La compuerta, pensada para que el conocimiento se gradúe,
terminó inflando el repositorio de átomos que describen código.

## 2. El spec que sostienen los átomos

### Propósito y fronteras
- deskops automatiza las obligaciones repetidas del flujo (rutear, ligar contexto, validar, commitear, borrar
  lo terminado, preservar el flujo de conocimiento) para que los agentes no gasten contexto recordándolas
  (`atom-deskops-automates-repeated-workflow-obligations`).
- Reduce la deriva de los agentes con unidades de trabajo pequeñas y persistidas, un ciclo de vida explícito y
  git más documentos estructurados (`atom-divide-and-conquer-persisted-operations`).
- Es un plugin sobre sldb, solo por su API pública; lo genérico que falte se pide a sldb
  (`atom-deskops-es-un-plugin-sobre-sldb-no-una-reimplementacion`). Lógica propia solo para lo que sldb no
  puede ser: git, despacho de agentes, cola de máquina, revisores en frío y superficies delgadas.
- Todo desk vive en git (`atom-deskops-exige-git-en-cada-desk`).

### Modelo de conocimiento (`knowledge-materialization-model.md`, `crossroad-knowledge-management`)
Señales → átomos → specs, docs y diagramas → código y tests → tareas, inbox y deriva → de vuelta a los átomos.
- **Átomo:** una pregunta 5W1H, una respuesta; sin metadata de uso (la trazabilidad inversa se deriva).
- **Specs:** formalizan átomos como contratos: esquemas, estados, transiciones, restricciones, políticas,
  entradas, salidas y lo prohibido (`atom-specs-formalize-atoms-as-contracts`).
- **Docs y diagramas:** materializaciones para personas; nunca fuente de lectura
  (`atom-materializations-are-projections-not-read-surfaces`).
- **Trazabilidad:** todo artefacto se rastrea hasta un átomo; un documento huérfano es una falla
  (`atom-orphan-artifacts-are-knowledge-system-failures`).

### Entidades
Tarea, board, ritual con transiciones y reglas, átomo y ADR, protoátomo y crossroad, contrato de
materialización, pill, recibo de revisión, corrida (run), rol y perfil de runtime, nota de inbox, ficha de repo.
Los campos que los átomos sostienen están en los dos informes; el esquema completo de cada modelo **no** se
puede reconstruir desde los átomos (ver §5).

### Ciclo de vida
- Las transiciones son aristas con condición y efectos declarados (`sets`, `terminal`), evaluadas por sldb; las
  compuertas de activación son reglas por tipo de tarea (recibos aceptados e intactos, dependencias cerradas).
- Cierre: `closeout verify` comprueba exactamente la evidencia declarada al crear la tarea; `closeout commit`
  hace un único commit atómico con trailers (`Task-Id`, `Closeout-Mode`, `Run-Id`…). Cierres excepcionales:
  `resolved-by` (el trabajo ya entró por PR), `supersede`, `retire`.
- Los rituales eran diagramas de actividad con **bucles de decisión explícitos** (¿cobertura de pills
  suficiente?, ¿tests en verde?, ¿existe el commit de cierre?). Hoy son prosa y la única arista de retorno es
  `task_returns_to_execution`.

### Reglas transversales
- Una invariante de un solo documento es un validador del modelo; una entre documentos es una regla
  (`atom-una-invariante-de-un-solo-documento-vive-como-validador-de-su-modelo`).
- Toda escritura pasa por una transacción de sldb con concurrencia optimista.
- Evidencia exacta al cerrar: "esta tarea declaró X; encontré Y".
- Los chequeos de deriva reportan y rutean; nunca reescriben en silencio
  (`atom-drift-checks-are-review-surfaces-not-mutators`).
- Honestidad de revisión: atestar solo lo leído, leer toda la salida del revisor, no aceptar una contradicción
  por agotar intentos, no extrapolar un PASS parcial.

### Políticas y superficies
- Roles con límites por allowlist de herramientas: solo el ejecutor escribe código y tests
  (`atom-role-tool-boundaries-and-evidence-surface`).
- Cada ejecutor en su worktree; los cambios solo de desk van en el checkout principal.
- Una sola taxonomía de operaciones servida igual a CLI, MCP y UI
  (`atom-una-taxonomia-de-comandos-servida-por-fastmcp`). La UI lee solo por vistas y escribe solo por
  operaciones con guarda de versión.

### Prohibido
Commits de cierre a mano; partir un entregable coherente en microtareas; leer materializaciones como fuente;
roles definidos en prompts editados a mano; atestar revisiones no ocurridas; dejar estado viejo en el workspace
activo; nombrar en docs comandos o rutas que no existen; que la deriva mute conocimiento; exigir tests a tareas
de docs; un átomo con su lista de usos; un spec que codifica conducta que nadie destiló; código actualizado sin
revisar átomos ni specs.

## 3. Lo que se perdió

### Por los borrados de specs
- `afdec7fbe` (16-10): las primitivas del ciclo de vida (checklist, condición, operador, arista, hook) y las
  rutinas por tarea. Pasó a un grafo único del desk.
- `93cc1943d` (06-11): 59 YAML (10 artefactos y 49 campos). Se perdió el **vocabulario de campos compartido**
  (`status`, `why`, `validation` como la misma dimensión en todos los artefactos); hoy cada modelo repite los
  suyos.
- `2a9d6b768` (12-12): `task_lifecycle.yaml`. Sus `next_actions` y `advance_when` pasaron a `RitualDoc`, donde
  están vacíos en los 24 rituales de los cinco desks.
- `a558fdf64` (07-06): los tres diagramas de actividad de los rituales, con sus bucles de decisión.

### Por átomos reescritos para describir el código (`afdec7fbe`, `7b4e06623` y otros)
Unos 40 átomos cambiaron de sentido conservando su id. Lo perdido:
- La arquitectura **spec → compilador → modelo → Markdown**, con los specs como fuente de verdad
  (`atom-spec-driven-artifact-architecture`, `atom-spec-fields-compile-into-model-fields`,
  `atom-field-oriented-document-composition`, `atom-self-generating-spec-derived-cli`).
- Un solo origen para los diagramas de estructura y de ciclo de vida (`atom-spec-to-visualization-pipeline`).
- La **progresión**: el ritual en prosa primero y su formalización cuando se estabiliza
  (`atom-rituals-precede-routines`, cuyo id hoy miente).
- Los **roles epistémicos** de las referencias entre átomos (`contradicts`, `supersedes`, `raises_question`,
  `explains`, `source`); hoy solo hay roles de cumplimiento.
- El principio económico de ruteo de modelos (API para revisar, plan para implementar, gratis para validar
  mecánicamente) (`atom-workflow-role-model-routing`).
- Una inversión de 180° con el id viejo: `atom-en-deskops-el-store-de-sldb-se-versiona-entero-y-solo-la-caché-se-ignora`
  dice hoy lo contrario de su nombre.

Varias reescrituras debieron ser una supersesión fechada, que es lo que pide la regla de honestidad.

### En `workflow-policy-reference.md` (nació como copia del `WORKFLOW.md` del proyecto cotizador)
Sin quedar en ningún átomo: el modelo de 4 zonas (ninguna capa referencia a la de abajo); las dimensiones de un
pill (tipo, alcance, idioma, naturaleza); la regla de no redundancia (el código es la verdad, los docs son
índice, los pills no repiten); la auditoría de contexto después de cada paso; la auditoría antes de cerrar
("confía en git, no en el archivo de tarea"); la caducidad de 6 meses del cajón ("sin cementerio"); los
disparadores de commit, la estrategia de ramas y la compuerta de CI.

## 4. Contradicciones principales
- Dónde vive el ciclo de vida: varios átomos citan `task_lifecycle.yaml`, borrado.
- Quién es dueño de los campos: tres átomos describen specs que no existen; otro dice que el modelo es la
  fuente.
- Layout de `.sldb/` en git: cuatro átomos dicen cuatro cosas distintas.
- Lenguajes del gate de tests: una decisión dice solo `.py`; dos átomos posteriores y el código aceptan TS y
  Node; los docs siguen diciendo solo `.py`.
- `message ack`: un átomo dice que cierra la nota, el código la borra, `InboxNoteDoc` conserva campos muertos.
- Board: los docs dicen que `add task` y `closeout` escriben `Board.md`; la decisión del 11-12 lo calcula desde
  el store.
- Fases: un átomo las pone en `BoardDoc.phases`, otro en `TaskDoc.phase`; ningún desk declara fases.
- La revisión barata: el átomo dice "compuerta documentada, no cumplimiento en runtime"; el código la exige.
- `TaskAggregateDoc` dice que cierra con sus hijos; el átomo y el manual dicen que solo con commit.
- `docs/` y `AGENTS.md` citan rutas, comandos y cifras que ya no existen (`deskops inbox`, `deskops.specs.mermaid`,
  "6 documentos de ciclo de vida y 7 reglas" cuando son 20 y 19).

## 5. Lo que ni los átomos ni los docs cubren
- El esquema completo de cada modelo (desapareció con los 59 YAML).
- El significado de cada `status`.
- Comentarios, hilos y revisión colaborativa (`CommentDoc` no tiene ni un átomo).
- Preguntas a una persona (HITL); un repo consumidor las improvisó en `desk/hitl/`.
- Jerarquía de tareas (macro y micro), herencia y validación por nivel.
- Trabajo hecho por una persona sin agente.
- Los estados vivos de una corrida y el contrato desacoplado del runtime (R7).
- El borrado en `ack`, `retirements.jsonl` y `closeout defer`.
- La huella del contrato y `anchor_state` (centrales para las revisiones).
- El contrato JSON de las vistas y la superficie HTTP de la UI.
- Los criterios de promoción (inbox o cajón a átomo o tarea).
- La gobernanza de los propios átomos: qué separa un átomo durable de una nota de cambio, y la supersesión
  obligatoria cuando una regla se invierte.

## 6. Qué implica
- Las reglas de fondo siguen en los átomos de intención (121) y en los docs de diseño; con eso se escribe el
  spec de deskops con los modelos de specIR.
- Los 98 átomos que describen código no son conocimiento: al pasar los átomos a specIR conviene no migrarlos
  como átomos (son historia de git o notas de cambio).
- La compuerta de cierre `atom|materialization` produce átomos de relleno; hay que revisarla junto con la
  gobernanza de átomos.
- Lo perdido del `WORKFLOW.md` original (no redundancia, auditoría antes de cerrar, caducidad del cajón) son
  candidatas a volver como reglas.
