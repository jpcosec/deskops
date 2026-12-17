# Modelo: qué hay en un desk

Cada cosa del desk es un **documento Markdown con frontmatter YAML**, de un **tipo** que fija sus campos y sus
reglas. El texto del cuerpo (las secciones `##`) también es parte del contrato: cada campo vive en el
frontmatter o en una sección con nombre fijo, y el documento se puede leer y reescribir sin perder nada
(ida y vuelta). Las descripciones de los campos están en inglés porque son el contrato que expone el sistema
(ayuda del CLI, esquema del MCP).

Los documentos son de **tres clases** (decisión de JP, 2026-12-16; ver [principios.md](principios.md)):

- **Declaración:** declaran un workflow y no se borran mientras el workflow exista (ritos, roles, perfiles de
  runtime, tipos de tarea, fichas de repo, configuración).
- **Ejecución:** documentan la ejecución de un workflow (tareas, pills, recibos, runs, notas del inbox, ítems
  del cajón). **Su último paso es su borrado**, declarado y rastreable en git. No hay legacy.
- **Generados o compuestos:** se calculan desde otros y no se editan a mano (board, salida de las vistas).

Esta página los agrupa por clase. El conocimiento estable (átomo, ADR, protoátomo, crossroad, materialización)
no es de deskops: ver la sección 4. El formato exacto en disco (qué campo va en el frontmatter y qué
campo en una sección, y las rutas) está en [formato.md](formato.md). Además, el sistema lee una **configuración del desk**
(al final de la página), que no es un documento.

**Convenciones que valen para todos:**

- `id`: estable y único dentro de su tipo, con un prefijo por convención (`task-…`, `pill-…`,
  `ritual-…`, `review-…`, `run-…`, `role-…`). Los documentos se citan entre sí como `Tipo:id`, por ejemplo
  `TaskDoc:task-x`.
- `tags`: etiquetas con espacio de nombres (`system:sldb`, `topic:testing`, `owner:jp`, `domain:a.b`). Un espacio
  de nombres no declarado se rechaza al escribir, y el error dice cómo declararlo. Los tags que ya implica el tipo
  no se repiten.
- `pointers`: dónde aplica algo, con prefijo de clase: `doc:<Tipo>:<id>`, `tag:<ns>:<valor>` o
  `code:<ruta>::<nombre calificado>`.
- Toda escritura pasa por las reglas del tipo. Si una escritura deja un documento inválido, se rechaza entera,
  venga del CLI, del MCP o de una edición a mano que después se registre.
- Algunos tipos comparten una base de "artefacto operativo" (tarea, pill, rito, board), que agrega `status`,
  `summary`, `tags`, `current_node` (nodo del ciclo de vida) e `history` (transiciones tomadas).


## 1. Declaración

### Rito (`RitualDoc`) — declaración

Un rito es un procedimiento repetible. Los tres ritos de ejecución, pruebas y cierre son además los **nodos del
ciclo de vida** de una tarea. Los demás (fase, revisión de contexto, triage del cajón) son procedimientos que se siguen a mano o con ayuda de agentes.

| Campo | Oblig. | Tipo | Qué es |
|---|---|---|---|
| `title` | sí | string | Short ritual title. |
| `id` | sí | string | Stable ritual identifier. |
| `status` |  | string | Primitive lifecycle status. |
| `summary` |  | string | Short semantic summary for the primitive. |
| `tags` |  | list[string] | Semantic tags placed at the end, using namespaced forms such as 'layer:workflow' or 'system:sldb'. |
| `current_node` |  | string | Current node of the artifact in its lifecycle graph (a ritual id, or 'complete'). |
| `history` |  | list[string] | Lifecycle transitions the artifact went through, by relation type. |
| `purpose` | sí | string | Why the ritual exists. |
| `trigger` | sí | string | When the ritual should be started. |
| `preconditions` |  | list[string] | Conditions that must hold before running the ritual. |
| `steps` |  | list[string] | Ordered prose steps to execute as part of the ritual; not document references. |
| `next_actions` |  | list[string] | What `deskops next` prints as the next actions at this ritual; when empty, `next` prints the ritual's steps instead. |
| `advance_when` |  | list[string] | What must hold for a task to leave this ritual by `deskops advance`; when empty, `next` prints the ritual's completion instead. |
| `validation` |  | list[string] | Checks that confirm the ritual was performed correctly. |
| `failure_modes` |  | list[string] | Common mistakes, drifts, or anti-patterns to avoid. |
| `completion` | sí | string | What indicates that the ritual has been completed. |
Un rito no se borra mientras el workflow exista. No hay un documento de "paso": los pasos son texto del rito.


### Rol (`RoleDoc`) y perfil de runtime (`RuntimeProfileDoc`) — declaración

Un **rol** dice qué agente lanzar: su prompt, su modelo, sus herramientas y cuánto contexto del proyecto hereda.
Un **perfil de runtime** traduce esos ajustes abstractos a los flags concretos de un binario de agente (pi,
claude, codex, opencode…). Sumar un runtime nuevo es escribir un perfil, no programar.

| Campo | Oblig. | Tipo | Qué es |
|---|---|---|---|
| `id` | sí | string | Stable role prompt identifier, conventionally 'role-<slug>'. |
| `name` | sí | string | Installed pi-agent role name, such as 'deskops-supervisor'. |
| `description` | sí | string | Short description of when to use this role prompt. |
| `kind` |  | string | Agent runtime kind (e.g. pi, claude, opencode). |
| `model` |  | string | Primary model ID. |
| `fallback_models` |  | list[string] | Fallback models. |
| `tools` |  | list[string] | Enabled tools. |
| `system_prompt_mode` |  | string | System prompt mode. |
| `inherit_project_context` |  | boolean | Inherit project context. |
| `inherit_skills` |  | boolean | Inherit project skills. |
| `default_context` |  | string | Default context type (e.g. fork). |
| `body` | sí | string | Full role prompt markdown body after the YAML frontmatter. |

| Campo | Oblig. | Tipo | Qué es |
|---|---|---|---|
| `title` | sí | string | Short primitive title. |
| `id` | sí | string | Stable primitive identifier. |
| `status` |  | string | Primitive lifecycle status. |
| `summary` |  | string | Short semantic summary for the primitive. |
| `tags` |  | list[string] | Semantic tags placed at the end using namespaced forms. |
| `kind` | sí | string | Runtime binary identifier this profile targets, matching RoleDoc.kind values (e.g. 'pi', 'claude', 'codex'). |
| `binary` | sí | string | Executable name or path Herdr invokes to start this runtime kind. |
| `model_flag` |  | string | CLI flag used to pass the primary model id; empty means this runtime has no model flag. |
| `fallback_models_flag` |  | string | CLI flag used to pass fallback model ids; empty means unsupported. |
| `fallback_models_join` |  | string | How multiple fallback model values are combined for fallback_models_flag: 'comma', 'space', or 'repeat'. |
| `tools_flag` |  | string | CLI flag used to pass the tool allowlist; empty means unsupported. |
| `tools_join` |  | string | How multiple tool values are combined for tools_flag: 'comma', 'space', or 'repeat'. |
| `system_prompt_flag` |  | string | CLI flag used to append or override the system prompt; empty means unsupported. |
| `system_prompt_delivery` |  | string | How the system prompt text reaches the flag: 'inline' passes it directly as the flag value, 'file' writes it to a session-scoped file and passes the file path. |
| `system_prompt` |  | string o null | Optional fixed system prompt text this profile carries (e.g. the isolated reviewer role); empty means the role provides the text. |
| `session_flag` |  | string | CLI flag used to pass the session/transcript file path; empty means this runtime has no resumable session concept. |
| `extra_args` |  | list[string] | Static CLI arguments always appended for this runtime, independent of role fields. |
| `unsupported_role_fields` |  | list[string] | RoleDoc field names this runtime cannot honor; used to warn instead of silently dropping role settings. |
| `notes` |  | string | Operational notes such as authentication requirements or version pins for this runtime. |


### Repositorio (`RepositoryDoc`) — declaración

Una ficha del registro de repos del ecosistema. Dice de qué rutas y temas es dueño el repo, para contestar
"¿de quién es esto?" y para saber a quién mandarle una nota.

| Campo | Oblig. | Tipo | Qué es |
|---|---|---|---|
| `name` | sí | string | Short human-readable name of the repository. |
| `id` |  | string o null | Stable unique identifier for the repository. |
| `path` |  | string o null | Relative path to the repository root from the ecosystem root. |
| `status` |  | string | Current status of the repository (e.g., active, maintenance, archived). |
| `description` | sí | string | Markdown description of the repository's purpose and scope. |
| `tags` |  | list[string] | Semantic tags for categorization (e.g., type:tool, layer:infra). |
| `owns_paths` |  | list[string] | Globs relative to the ecosystem root of the paths this repository owns. |
| `owns_topics` |  | list[string] | Topics this repository owns (answers `deskops owner <topic>`). |


La **configuración del desk** (sección 5) y los **tipos de tarea** (en la tarea) también son declaración.

## 2. Ejecución

Todos terminan borrados. Cómo termina cada uno está al final de su sección.

### Tarea (`TaskDoc`) — ejecución

La unidad de trabajo. Debe ser **autocontenida**: un agente sin contexto la lee sola y puede restablecer qué hay
que hacer sin adivinar. Las tareas activas viven en `desk/tasks/`, una por archivo.

| Campo | Oblig. | Tipo | Qué es |
|---|---|---|---|
| `title` | sí | string | Short action-oriented task title. |
| `id` | sí | string | Stable task identifier. |
| `status` | sí | string | Current task state, typically active or blocked. |
| `summary` |  | string | Short semantic summary for the primitive. |
| `tags` |  | list[string] | Semantic tags placed at the end, using namespaced forms such as 'system:sldb' or 'language:python'. |
| `current_node` |  | string | Current node of the artifact in its lifecycle graph (a ritual id, or 'complete'). |
| `history` |  | list[string] | Lifecycle transitions the artifact went through, by relation type. |
| `why` |  | string o null | Rationale or business driver behind the task. |
| `goal` | sí | string | Concrete intended result for the task. |
| `scope` | sí | string | What is in and out of scope for the task. |
| `references` |  | list[string] | Relevant references such as files, docs, commits, or commands. |
| `depends_on` |  | list[string] | Task identifiers that must complete first. |
| `pills` |  | list[string] | Pill identifiers required for safe execution of the task. |
| `files` |  | list[string] | Files or paths expected to change during the task. |
| `pointers` |  | list[string] | Where this applies, as pointers with a class prefix: 'doc:<Model>:<id>', 'tag:<namespace>:<value>' or 'code:<path>::<qualified_name>'. Optional; the free-text where/files stay as they are. |
| `implementation_path` | sí | string | Suggested implementation path for completing the task. |
| `validation` |  | list[string] | Tests, checks, or commands required before closure. |
| `done_when` | sí | string | Observable completion rule for the task. |
| `task_type` |  | string | Workflow task type such as design, implementation, test, reflection, or closeout. |
| `inherits_from` |  | list[string] | Task identifiers that provide inherited workflow context. |
| `inherit_acceptance_context` |  | boolean | Whether validation and done-when context should be inherited from referenced tasks. |
| `atoms` |  | list[string] | Atoms explicitly bound to the task. Los átomos son de specIR: es una referencia a su store. |
| `from_drawer` |  | string | Repo-relative path of the desk/drawer/ file this task was authored from; empty when it was not. |
| `phase` |  | string | DAG phase id this task belongs to, as declared by the Board; empty when it belongs to none. Edited with 'deskops edit task'; there is no phase command. |
| `closeout_evidence` |  | list[string] | Evidence the closeout gate requires, declared when the task is created. Closed vocabulary: tests, commit, atom, materialization, document, external. |

**Notas sobre los campos:** la descripción de `task_type` y de `status` es la del contrato heredado. Los
valores válidos están en [ciclo-de-vida.md](ciclo-de-vida.md#consistencia): `task_type` es uno de los 7 tipos
registrados, y `status` lo fijan solo las transiciones.

**Invariantes:**

- `status`, `current_node`, `history` y `task_type` son consistentes entre sí (ver
  [ciclo-de-vida.md](ciclo-de-vida.md#consistencia)). Una escritura que los deje inconsistentes se rechaza.
- `edit task` no puede cambiar los campos del ciclo de vida: solo los cambian *avanzar* y *cerrar*.
- `closeout_evidence` usa un vocabulario cerrado: `tests`, `commit`, `atom`, `materialization`, `document`,
  `external`. Las evidencias `atom` y `materialization` se verifican contra el store de specIR (decisión abierta: si siguen en el vocabulario). Una tarea nueva tiene que declararla, directamente o a través de su tipo.
- `depends_on` nombra ids de tareas. Una tarea no se activa hasta que todas sus dependencias estén cerradas.
- Si una tarea liga pills, al cerrarse debe mostrar a dónde fluyó lo estable de cada una (un átomo de specIR o
  código) antes de que la pill se borre; hoy solo se avisa.

**Tipos de tarea.** Cada tipo es un subtipo de tarea con `task_type` fijo. Hoy no agrega campos: solo cambia
las compuertas. El tipo es una **declaración**: debería declararse como dato, y un repo podría declarar los
suyos extendiendo otro (una tarea de UI con campos y hooks propios). Hoy son clases de código y ningún repo
declara los suyos (pendiente, ver [principios.md](principios.md) §4).

| Tipo | `task_type` | Para qué | Se activa con | Se cierra con |
|---|---|---|---|---|
| Código | `task.code` | Cambiar código | recibos `preflight` y `bundle` aceptados, de un motor (no humano) | tests + commit + (atom o materialization) |
| Depuración | `task.debug` | Arreglar un error reproducible | `preflight` de un motor + `reproduction` | tests + commit + (atom o materialization) |
| Refactor | `task.refactor` | Cambiar estructura sin cambiar comportamiento | lo de code + recibo `goldens` | lo de code + `goldens` |
| Documentación | `task.docs` | Solo documentos | `preflight` de un motor | commit + document |
| Decisión | `task.decision` | Una decisión del dueño | recibo `owner` | commit + document |
| Externa | `task.external` | Trabajo que vive fuera del repo | `preflight` de un motor | external (URL http/https) |
| Agregada | `task.aggregate` | Agrupa tareas hijas | sus dependencias cerradas | commit |

Todas exigen además que sus dependencias estén cerradas para activarse.

**Cómo termina:** el commit de cierre (`closeout commit`) borra el archivo de la tarea. Una tarea reemplazada
también se borra, con su motivo y una referencia que exista en el mensaje del commit. El historial queda en git.
Antes de borrarse, la evidencia que mostró vive en los recibos `evidence` (que a su vez se borran con ella).

### Pill (`PillDoc`) — ejecución

Contexto **transitorio** que una tarea necesita para no equivocarse. Se liga a tareas, y una misma pill sirve a
varias. Al cerrar la tarea que la usó, lo estable de la pill fluye al código (un test, un lint, una regla) o a un
átomo de specIR, y la pill se borra.

| Campo | Oblig. | Tipo | Qué es |
|---|---|---|---|
| `title` | sí | string | Pill title, including semantic prefix when useful, such as 'ADR:' or 'Pattern:'. |
| `id` | sí | string | Stable pill identifier. |
| `status` |  | string o null | Pill lifecycle status. |
| `summary` |  | string o null | Short semantic summary for the pill. |
| `tags` |  | list[string] | Semantic tags placed at the end, using namespaced forms such as 'language:python' or 'library:pydantic'. |
| `current_node` |  | string o null | Current node in the operational routine. |
| `history` |  | list[string] o null | Operational transition history. |
| `what` | sí | string | What the pill defines or clarifies. |
| `why` | sí | string | Why this context matters for implementation or refactoring. |
| `when` | sí | string | When this pill should be applied. |
| `where` | sí | string | Where this pill applies, either as general scope or as references to existing code or docs. |
| `how` | sí | string | How to apply the guidance in practice. |
| `how_not` | sí | string | How not to apply the guidance or what to avoid. |
| `pointers` |  | list[string] | Where this applies, as pointers with a class prefix: 'doc:<Model>:<id>', 'tag:<namespace>:<value>' or 'code:<path>::<qualified_name>'. Optional; the free-text where/files stay as they are. |


**Cómo termina:** borrada al graduar. El commit que la borra dice a dónde fluyó su contenido (o que se descartó).
El contrato de ese flujo con specIR está en [a-specir.md](a-specir.md) §3.1 y queda por acordar con specIR; hoy
solo hay una alerta al escribir.


### Recibo de revisión (`ReviewDoc`) — ejecución

Registra una revisión o una evidencia **atada a la versión exacta** de lo que revisó: guarda el hash de la
entrada y, si el documento cambió después, el recibo deja de estar "intacto" y deja de valer para las
compuertas.

| Tipo de recibo | Lo produce | Sirve para |
|---|---|---|
| `preflight` | Un modelo barato y aislado que lee solo la tarea | Activar code, debug, refactor, docs y external |
| `bundle` | Un modelo aislado con la tarea y todo su contexto (ritos, pills, átomos de specIR, archivos) | Activar code y refactor |
| `reproduction` | El operador, con la evidencia de que el error se reproduce | Activar debug |
| `goldens` | El operador, con salidas de referencia de antes y después | Activar y cerrar refactor |
| `owner` | El dueño del repo | Activar decision |
| `node` | Un modelo, sobre un nodo de un plan del cajón | Revisar planes antes de crear tareas |
| `doc` | Un modelo, sobre cualquier documento y sus vecinos | Revisión general |
| `evidence` | La verificación del cierre, uno por cada evidencia declarada (`fact`) | Cerrar la tarea |

| Campo | Oblig. | Tipo | Qué es |
|---|---|---|---|
| `id` | sí | string | Stable review identifier: 'review-<task-id>-<kind>-<n>'. |
| `title` | sí | string | Short human-readable label for the review. |
| `kind` | sí | enum[preflight,bundle,reproduction,goldens,owner,node,doc,evidence] | Review kind: preflight, bundle, reproduction, goldens, owner, node, doc, or evidence. |
| `fact` |  | enum[,tests,commit,atom,materialization,document,external] | Closeout evidence kind a kind 'evidence' receipt records; empty for every other kind. |
| `value` |  | string | What the closeout producer verified (kind 'evidence'): sorted items joined by newlines. |
| `subject` |  | string | Document anchor 'doc:<Model>:<id>' (optionally pinned with @sha256:<hash>); empty for reviews of plan nodes. |
| `subject_ref` |  | string | Plan-node reference '<plan>/dag.yaml#node:<ID>'; empty when subject names a document. |
| `engine` |  | string | RuntimeProfileDoc name that produced the review, or 'human'. |
| `actor` |  | string | Identity that ran or disposed of the review. |
| `run_dir` |  | string | Run evidence directory under runs/, relative to the project root. |
| `input_sha256` |  | string | SHA-256 of the review input, 64 lowercase hex digits or empty. |
| `contract_sha256` |  | string | Preflight/bundle: SHA-256 of the review input with the TaskDoc text replaced by its __contract__ digest; review status compares it instead of input_sha256. |
| `output_sha256` |  | string | SHA-256 of the review output, 64 lowercase hex digits or empty. |
| `verdict` |  | enum[pending,accepted,rejected,incomplete] | Review verdict: pending, accepted, rejected, or incomplete. |
| `reason` |  | string | Why the verdict was reached; required when accepted or rejected. |
| `created_at` | sí | string | ISO 8601 timestamp when the review receipt was created. |
| `disposed_at` |  | string | ISO 8601 timestamp of the disposition; empty while pending. |
| `disposed_by` |  | string | Identity that disposed of the review; empty while pending. |
| `summary` |  | string | What was reviewed and what evidence the receipt records. |
| `disposition` |  | string | Verdict rationale and who disposed of the review. |
| `tags` |  | list[string] | Semantic tags placed at the end. |

**Invariantes:** `reason` es obligatorio si el veredicto es `accepted` o `rejected`. Cuando una compuerta pide
`engine != human`, el recibo tiene que venir de un motor y no de una persona. Un recibo vale solo si está
**intacto**: el documento revisado no cambió desde que se emitió.


**Cómo termina:** se borra junto con la tarea que revisó, en el commit de cierre. Un recibo de un plan del
cajón se borra con el plan. Hoy los recibos sobreviven al cierre (207 en `desk/reviews/`): eso se corrige.


### Run (`RunDoc`) — ejecución

Un intento supervisado de un agente sobre una tarea. Cada intento tiene su propio run (`run-<agente>`,
`run-<agente>-a2`…). Se escribe al despachar, con la intención registrada, y se completa cuando se confirma que
el agente arrancó y cuando termina. Las descripciones nombran scion porque es el runtime original; con paseo
los campos significan lo mismo (ver [formato.md](formato.md#7-despacho)).

| Campo | Oblig. | Tipo | Qué es |
|---|---|---|---|
| `id` | sí | string | Stable run identifier, 'run-<agent_slug>' for attempt 1, 'run-<agent_slug>-a2' for attempt 2. |
| `title` | sí | string | Short human-readable label for the run. |
| `summary` | sí | string | Short summary of what this run attempted and its result. |
| `task_id` | sí | string | TaskDoc identifier this run executed against. |
| `role_id` | sí | string | RoleDoc identifier that was dispatched for this run. |
| `kind` | sí | string | Runtime binary identifier used for this run, matching RuntimeProfileDoc.kind. |
| `run_dir` | sí | string | Path to the run evidence directory under runs/subagents/, relative to the project root. |
| `herdr_pane_id` |  | string | Herdr pane identifier the agent ran in; empty if not recorded or the pane no longer exists. |
| `session_path` |  | string | Path to the session/transcript file produced by the runtime, relative to the project root. |
| `session_sha256` |  | string | SHA-256 digest of the session file at the time it was last recorded, matching the closeout commit trailer. |
| `started_at` | sí | string | ISO 8601 timestamp when the run started. |
| `intent_at` |  | string | ISO 8601 timestamp when the runtime template recorded the dispatch intent. |
| `dispatch_confirmed_at` |  | string | ISO 8601 timestamp when the agent was observed in Scion; empty until confirmed. |
| `external_ref` |  | string | External reference of the run, e.g. 'scion://agent/<slug>'. |
| `ended_at` |  | string | ISO 8601 timestamp when the run ended; empty while the run is in progress. |
| `outcome` |  | string | Run outcome: in_progress, success, failure, or aborted. |
| `limits_exceeded_reason` |  | string | max_turns or max_duration when the run stopped with limits_exceeded (read from the agent's [LIMITS_EXCEEDED] log line); empty if not applicable or not recorded. |
| `commit_sha` |  | string | Git commit hash of the closeout commit linked to this run; empty until closeout completes. |
| `tags` |  | list[string] | Semantic tags placed at the end, using namespaced forms such as 'system:deskops'. |

**Cómo termina:** la corrida se borra al cerrar su tarea. Lo que queda de su evidencia es el hash de la sesión en
el trailer del commit de cierre. Hoy las corridas nunca se borran; se corrige.


### Nota del inbox (`InboxNoteDoc`) — ejecución

Un mensaje que llegó al desk, de otro repo o del sistema. Se *reconoce* (ack) con un motivo, que queda en `desk/retirements.jsonl`, o se convierte en
una tarea que la referencia y después se reconoce.

| Campo | Oblig. | Tipo | Qué es |
|---|---|---|---|
| `kind` | sí | enum[unclear,suggestion,alert] | Inbox note type: unresolved confusion, an improvement proposal, or a system alert to the desk. |
| `sender_project` |  | string o null | Project that sent the inbox message, resolved from the repo registry when possible. |
| `target_project` |  | string o null | Project the inbox note targets, resolved from the shared desk identity contract. |
| `created_at` | sí | string | Timestamp for when the inbox note was created. |
| `status` | sí | enum[open] | The inbox note is always open: `deskops message ack` deletes it instead of closing it. |
| `conversation_ref` |  | string o null | Optional conversation reference in the form "<thread>/<message id>" or just "<thread>" (e.g. "#acuerdos-sldb1/1234"); empty is not written. |
| `title` | sí | string | Inbox note title shown as the H1 heading. |
| `body` | sí | string | Markdown body describing the question or suggestion in detail. |


**Cómo termina:** `message ack` borra la nota y anota el motivo en el rastro de borrados. El archivo no guarda
quién la reconoció.

Hoy la llegada de una nota no dispara nada. Con hooks por tipo de documento (ver
[ciclo-de-vida.md](ciclo-de-vida.md#hooks)), la llegada levantaría una alerta y, según la nota, abriría una
tarea para un bug o lanzaría un test o un lint. Pendiente.


### Documentos de ejecución que faltan (pendientes)

No decididos en su forma; se listan para que la reconstrucción los prevea.

- **Pregunta a una persona (HITL):** qué bloquea, la pregunta, la respuesta, quién respondió y cuándo. Un repo
  consumidor la improvisó en `desk/hitl/`. Terminaría borrada al responderse, con la respuesta anotada en el
  commit o en el documento que desbloquea.
- **Decisión liviana:** una decisión de trabajo que no va al spec (a diferencia de un ADR, que es de specIR).
  Se borra al cerrar la tarea; lo durable que tenga fluye antes a un átomo de specIR.
- **Comentario:** una nota anclada a un trozo de texto de un documento, que se entera de que el texto cambió.
  Existe como operación; su modelo de documento queda por declarar. Se borra al resolverse.

## 3. Generados o compuestos

### Board (`BoardDoc`) — compuesto

Un documento **compuesto**: la superficie de ruteo del desk activo: `desk/tasks/Board.md`. Las tareas que rutea **no** se listan a mano:
son las tareas de `desk/tasks/`. El board declara las fases y las pills y ritos que valen para todo el desk.

| Campo | Oblig. | Tipo | Qué es |
|---|---|---|---|
| `title` | sí | string | Board title for one active routing surface. |
| `id` | sí | string | Stable board identifier. |
| `status` |  | string | Primitive lifecycle status. |
| `summary` |  | string | Short semantic summary for the primitive. |
| `tags` |  | list[string] | Semantic tags placed at the end, using namespaced forms such as 'system:sldb'. |
| `current_node` |  | string | Current node of the artifact in its lifecycle graph (a ritual id, or 'complete'). |
| `history` |  | list[string] | Lifecycle transitions the artifact went through, by relation type. |
| `scope` | sí | string | What area or workspace this board routes. |
| `purpose` | sí | string | Why this board exists and what it indexes. |
| `pills` |  | list[string] | Active pill document references routed by this board. |
| `rituals` |  | list[string] | Ritual document references relevant to this board. |
| `phases` |  | list[Phase] | DAG phase definitions: id and integration. A task names its phase in its own `phase` field; t field existed. |
| `notes` |  | string | Short operational notes about the current routed set. |

Una **fase** tiene `id`, la validación de integración que se corre al cerrarla y sus tareas. La tarea nombra su
fase en su propio campo `phase`.

**Cómo termina:** el board no termina; se recalcula. Qué campos del board son escritos a mano (fases, pills y
ritos que valen para todo el desk) y cuáles calculados queda como decisión abierta.


- **Índice de runs** y la **salida de las vistas** (ver [superficies.md](superficies.md)) se calculan y no se editan.
- Las **materializaciones** (un doc generado desde átomos) pasan a specIR.

## 4. Conocimiento estable: es de specIR

Átomo, ADR, protoátomo, crossroad, contrato de materialización y los namespaces de tags del conocimiento
pasan a specIR, que es dueño del conocimiento estable. deskops no los modela. Qué pasa, con qué contrato y qué
conserva deskops: [a-specir.md](a-specir.md). Los documentos `StepDoc` y `FAQDoc` se borran (0 documentos en
los cinco desks).

## 5. Documentos de ejecución que no tienen modelo y configuración

- **Ítems del cajón** (ejecución) (`desk/drawer/`): archivos libres (notas, planes con un `dag.yaml` de nodos, issues con sus
  adjuntos). No tienen forma de tarea a propósito. Una tarea se escribe completa *desde* un ítem del cajón, y la
  tarea guarda de cuál salió. La excepción son las **tareas diferidas** (`desk/drawer/tasks/`): siguen siendo
  tareas, con `status: deferred` y fuera del ciclo de vida.
- **Issues** (ejecución) (`desk/drawer/issues/`): problemas registrados con id, estado y título. Se cierran con motivo.
- **Índice de runs** (generado) (`runs/subagents/index.jsonl`): una línea por run, más la carpeta de evidencia de cada run.
- **Configuración del desk** (declaración): `desk/config.json` (compartida y versionada) y `desk/config.local.json` (de la
  máquina, no versionada). Se escribe con un comando que la valida. Los tipos y los valores por defecto están en
  [formato.md](formato.md#8-configuración).

| Clave | Qué configura |
|---|---|
| `project_identity` | La identidad canónica del desk en el ecosistema. |
| `dispatch` | El runtime de agentes (`scion`, un contenedor por agente, o `paseo`, un daemon local), los ajustes de lanzamiento por rol (rol, proveedor, modelo, modo) y las compuertas rápidas que ejecutor y tester deben pasar. |
| `integrate` | El remoto y la rama que reciben la integración, la suite completa y su timeout, el lock de tests, y si integra con push directo o con PR. |
| `identity` | El agente "identidad" del desk que se despierta cuando llega una nota al inbox, y el comando para hacerlo. |
| `queue_jobs` | Los tipos de trabajo de la cola de la máquina: comando, timeout y códigos de salida que se reintentan. |
| `queue_min_available_gb`, `queue_max_psi_avg60` | Cuánta memoria libre hace falta para arrancar un trabajo de la cola. |
| `closeout_test_patterns` | Qué archivos cuentan como tests para la evidencia `tests` (para repos en otros lenguajes). |
| `unowned_target` | El repo que recibe las notas dirigidas a "lo que nadie tiene". |
| `sandbox`, `versions` | Política de sandbox y versiones esperadas del formato del desk y de los modelos. |

