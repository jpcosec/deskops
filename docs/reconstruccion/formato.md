# Formatos: cómo queda todo en disco

Esta página fija lo que [modelo.md](modelo.md) y [ciclo-de-vida.md](ciclo-de-vida.md) dejan en prosa: dónde
vive cada cosa, el formato de los documentos, el lenguaje de las reglas, cómo se calculan los hashes, los
commits que hace el sistema y los artefactos del despacho. Se verificó recorriendo un desk vacío de punta a
punta: inicializar, crear una tarea, revisarla, avanzarla, cerrarla y diferir otra.

## 1. Estructura de carpetas

| Ruta | Contiene | Versionado |
|---|---|---|
| `desk/tasks/` | Una tarea activa por archivo (`task-<slug>.md`) y `Board.md`. | sí |
| `desk/rituals/` | Los ritos (`execution.md`, `testing.md`, `closeout.md`, `phase.md`, más los que el repo agregue). | sí |
| `desk/lifecycle/` | El grafo del ciclo de vida: tipos de transición (`type-<verbo>.md`), transiciones (`<rito>-<verbo>.md`) y reglas (`rule-<nombre>.md`). | sí |
| `desk/contexts/` | Pills. | sí |
| `desk/atoms/` | Átomos, planos o en carpetas por el eje de tags configurado. | sí |
| `desk/reviews/<tarea>/` | Recibos de una tarea: `<kind>-<n>.md` y `evidence-<fact>-<n>.md`. El commit de cierre los incluye; el **siguiente** cierre de cualquier tarea (commit, defer, supersede…) borra del desk las carpetas de tareas ya cerradas, y git las conserva en su commit de cierre (decisión de JP, 2026-12-13). | sí |
| `desk/inbox/` | Notas recibidas. | sí |
| `desk/drawer/` | Cajón: `tasks/` (tareas diferidas), `plans/<plan>/` (planes con `dag.yaml`), `issues/` y notas sueltas. | sí |
| `desk/roles/`, `desk/runtimes/` | Roles y perfiles de runtime. | sí |
| `desk/registry/` | Fichas del registro de repos (en el desk que hace de registro del ecosistema). | sí |
| `desk/config.json` | Configuración compartida. | sí |
| `desk/config.local.json` | Configuración de la máquina. Se fusiona encima de la compartida, clave a clave. | no |
| `runs/subagents/` | Una carpeta de evidencia por run o revisión, más `index.jsonl`. | el índice y el `run.md` sí |
| `.worktrees/<agente>/` | Copias de trabajo de los agentes despachados. | no |
| `.sldb/store.yaml` | La declaración del store: tipos registrados, espacios de nombres de tags, grafo del proyecto. | sí |
| `.sldb/core/` | El índice derivado (SQLite). Se reconstruye desde los archivos. | no |

Una tarea **cerrada se borra** de `desk/tasks/` en su commit de cierre: sigue existiendo en la historia de git.
Sus recibos quedan en `desk/reviews/<tarea>/` hasta el cierre siguiente, que los saca del desk. Una tarea **diferida se mueve** a `desk/drawer/tasks/` con
`status: deferred` y `current_node` vacío: sigue siendo una tarea, fuera del ciclo de vida. El resto del cajón
son archivos libres.

## 2. Documento

```markdown
---
sldb: {by: agent, at: '2026-12-16T00:29:52Z', authority: generated, via: create_document}
id: task-probar-el-flujo
status: draft
current_node: ritual-execution
history: []
task_type: task.docs
references: []
depends_on: []
tags: []
---

# Probar el flujo

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

g
```

- El bloque `sldb:` del frontmatter es procedencia (quién, cuándo, por qué vía). Lo escribe la plataforma.
- El `title` es el H1. Cada campo de texto largo es una sección `##` con un título fijo y una línea de ayuda en
  cursiva, que no es parte del valor. Los campos cortos, las listas y los identificadores van en el frontmatter.
- Una lista en una sección se escribe como viñetas `- `.
- Qué campo va dónde lo declara el tipo. En la tarea van como sección: `why` (Rationale), `goal`, `scope`,
  `implementation_path`, `validation` y `done_when`. El resto va en el frontmatter.

## 3. Reglas

Una regla es un documento con estos campos:

| Campo | Valor |
|---|---|
| `subject` | A qué documentos aplica: `model <= TaskCodeDoc` (ese tipo y sus subtipos). |
| `where` | Filtro adicional, con el mismo lenguaje (por ejemplo `current_node = "ritual-closeout"`). Vacío significa todos. |
| `condition` | El predicado que tiene que cumplirse. |
| `severity` | `error` (bloquea) o `alert` (avisa). |
| `moment` | `on_write` (al escribir), `on_check` (al revisar el store) u `on_transition` (al intentar una transición de un documento que cumple `where`). |
| `message` | El texto que ve quien choca con la regla. |

**Lenguaje de predicados** (el subconjunto que usa deskops):

```
expr      := expr "or" expr | expr "and" expr | "not" expr | "(" expr ")" | atom
atom      := campo cmp literal | "has(" campo ")" | "nonempty(" campo ")" | "model" "<=" Tipo
           | ("any" | "all" | "none") "(" camino ":" expr ")"
camino    := campo        (los documentos a los que apunta ese campo, por ejemplo depends_on)
           | "^" campo    (los documentos cuyo campo apunta a éste, por ejemplo ^subject: los recibos de la tarea)
cmp       := "=" | "!="
literal   := "cadena"
```

- `not` liga más que `and`, y `and` más que `or`.
- `has(f)`: el campo existe y no es vacío. `nonempty(f)`: existe y, si es lista o texto, no está vacío.
- `all` sobre un camino vacío es verdadero, y `any` es falso.
- Al atravesar un campo de referencia, el documento destino expone `anchor_state` (ver la sección 4).
- Cuando una regla falla, el error nombra la regla, el documento, el mensaje, el predicado y lo que se vio.

Ejemplo (la activación de `task.docs`):

```yaml
subject: model <= TaskDocsDoc
where: current_node = "ritual-execution"
condition: 'any(^subject: anchor_state = "intact" and verdict = "accepted" and kind = "preflight" and engine != "human") and all(depends_on: status = "closed")'
severity: error
moment: on_transition
```

**Transición** (`desk/lifecycle/<rito>-<verbo>.md`):

```yaml
source_id: RitualDoc:ritual-testing
target_id: RitualDoc:ritual-closeout
relation_type: task_hands_to_closeout
condition: nonempty(validation)
attributes:
  sets: {status: ready_for_closeout}
  terminal: false
  manual: false        # true: solo se toma pidiéndola (volver atrás, supersede, resolved-by)
```

Cada `relation_type` tiene un documento de tipo (`type-<verbo>.md`) con su nombre, su dirección, su
cardinalidad y los tipos de origen y de destino (ritos).

## 4. Hashes y recibos intactos

- **Hash de campo:** la plataforma guarda un hash por campo de cada documento.
- **Hash de contrato:** el sha256 de las líneas `<campo>=<hash del campo>`, ordenadas por nombre de campo y
  unidas por `\n`. Entran solo los campos que el tipo declara como contrato; si no declara ninguno, entran
  todos. El contrato de la tarea es `title`, `goal`, `scope`, `implementation_path`, `files`, `validation` y
  `done_when`. Cambiar el estado o los tags de una tarea **no** invalida sus recibos; cambiar su objetivo sí.
- **Anclaje:** el `subject` de un recibo se guarda como `doc:<Tipo>:<id>@sha256:<hash de contrato>`.
- **`anchor_state`** de esa referencia: `intact` si el hash guardado es el actual, `changed` si es distinto y
  `lost` si el documento ya no está o la referencia no tiene hash. Se calcula al leer, nunca se escribe.
- `input_sha256`: hash de la entrada exacta que leyó el revisor. `contract_sha256`: lo mismo, pero con el texto
  de la tarea reemplazado por su hash de contrato. Con eso "estado de revisiones" sabe si un recibo quedó viejo
  sin llamar al modelo.

## 5. Revisión en frío

- El revisor es un **perfil de runtime**. El perfil por defecto es un modelo barato (`pi` con deepseek-flash).
- La entrada es un archivo con bloques `FILE:<ruta>` seguidos del contenido, y al final un bloque
  `FILE:instruccion` con lo que se pide. Preflight usa solo la tarea. Bundle agrega los ritos, pills, átomos y
  archivos ligados. Nodo usa el contrato del nodo, sus vecinos y sus compuertas. Documento usa el documento y
  sus vecinos a un salto.
- El proceso se lanza sin herramientas, sin sesión, sin memoria y sin configuración del usuario. La entrada va
  por stdin. El prompt de sistema le pide cuatro secciones: `REFORMULACION`, `AMBIGUEDADES` (cada una con cita
  textual), `DRY-RUN` y `FUTURO`, en 350 palabras como máximo.
- Carpeta de evidencia: `runs/subagents/<fecha>/context-review/<tarea>/<kind>/<input_sha256>/attempt-<n>/`, con
  `input.md`, `output.md`, `stderr.log`, `manifest.json` (el argv, el modelo, las banderas de aislamiento, el
  perfil y por qué se eligió, y las fuentes con su hash) y `receipt.json`.
- El recibo nace `pending`. **El veredicto no lo saca el modelo**: lo escribe quien coordina (disponer), con un
  motivo, después de comparar la reformulación con la intención. Hay un máximo de intentos por entrada (2 por
  defecto). Para revisar de nuevo hay que forzarlo con un motivo.
- Plan del cajón para revisar por nodo: `desk/drawer/plans/<plan>/dag.yaml` con `hierarchy.root`,
  `hierarchy.packages[]` y `tasks[]`. Cada nodo tiene `id`, `title`, `kind`, `owner_repo`, `node_role`,
  `parent_id`, `children`, `scope`, `acceptance`, `output_scope`, `depends_on` y `requires`, más un mapa
  `gates` (cada compuerta con `produced_by`). Junto al dag pueden estar `brief.md`, `alcance.md`,
  `decisiones.md` y `context-review-guide.md`, que entran a la revisión.

## 6. Commits del sistema

Asunto y trailers del commit de cierre:

```
closeout: task-probar-el-flujo

Task-Id: task-probar-el-flujo
Closeout-Mode: manual
Closeout-Reason: prueba
Reviews-Path: desk/reviews/task-probar-el-flujo
```

| Trailer | Cuándo |
|---|---|
| `Task-Id` | Siempre. |
| `Closeout-Mode` | `record` (con run), `manual` (sin run), `resolved-by`, `superseded`, `legacy-resolved` (retire) o `deferred`. |
| `Closeout-Reason` | Si se dio un motivo (obligatorio en `manual`, `superseded`, `resolved-by` y `deferred`). |
| `Closeout-Ref`, `Closeout-Test` | En resolved-by y supersede: el commit o la ruta, y el test. |
| `Run-Id`, `Run-Dir`, `Session-Sha256` | Cuando el cierre se enlaza a un run. |
| `Reviews-Path` | Dónde quedaron los recibos de la tarea. |
| `Drawer-Path` | En defer: a dónde fue la tarea. |
| `Closeout-Validation`, `Closeout-Review`, `Closeout-Authorized-By` | Lo que se validó, la revisión que respalda el cierre y quién lo autorizó, cuando aplica. |

- El asunto del diferido es `desk(drawer): defer <tarea> [skip ci]`.
- Cada cierre agrega una línea a `runs/subagents/index.jsonl`:
  `{"task_id", "run_id", "run_dir", "session_sha256", "mode", "commit"}`.
- Integrar encuentra el cierre de una tarea buscando su trailer `Task-Id`.

## 7. Despacho

- Nombre del agente: se deriva del id de la tarea y del rol. Rama: `deskops/<agente>`. Copia de trabajo:
  `.worktrees/<agente>/`. La rama de cada tarea para el modo PR de integrar es `task/<tarea>`.
- Run: `run-<agente>` (intento 1), `run-<agente>-a2`… Su `run.md` vive en la carpeta del run, bajo
  `runs/subagents/`, y se commitea al despachar.
- Una tarea "ya tiene agente" si el runtime lista un agente `running` cuyo nombre empieza con la identidad
  de la tarea.
- Confirmación: `dispatch_confirmed_at` se llena cuando se observa al agente en el runtime. `external_ref` es
  `scion://agent/<agente>` en scion.
- Códigos de salida del despacho: `3` (ocupado: falta memoria, la tarea ya tiene agente o el tester espera la
  rama del ejecutor; la cola lo reintenta), `4` (el agente sigue vivo), `5` (se agotaron los intentos), `6`
  (error del runtime), `7` (ya entregado) y `8` (error de la copia de trabajo).

## 8. Configuración

`desk/config.json` y `desk/config.local.json` se fusionan en ese orden: la local gana clave por clave. Un JSON
roto no frena el sistema: queda como aviso.

| Clave | Tipo y valor por defecto |
|---|---|
| `project_identity` | texto, `unknown-project` |
| `versions` | `{desk_format, model_version}`, `1.0.0` |
| `sandbox` | `{enabled: false, sandbox_root: ".tmp/deskops-sandbox"}` |
| `atom_folder_axis` | nombre de espacio de tags, o nulo (carpeta plana) |
| `queue_jobs` | `{<tipo>: {run: [argv], timeout: seg, retry_exit_codes: [int]}}`. Se siembran `dispatch-executor`, `dispatch-tester` y `dispatch-reap`, con timeout 600 y reintento con el código 3. |
| `queue_min_available_gb` | número, `8` |
| `queue_max_psi_avg60` | número, `10` |
| `dispatch` | `{runtime: scion\|paseo, project, workspace, templates_dir, context_file, roles: {executor\|tester: {role, harness, model_alias, harness_auth, env_config, provider, model, mode}}, roles_root, quick_gates: [argv]}` |
| `integrate` | `{remote_url, branch, suite: [argv], suite_timeout, tests_lock, tools_checkout, push_env: {}, mode: push\|pr}` |
| `identity` | `{scion_project, agent, wake: bool, command: [argv con {agent}, {project}, {note}]}` |
| `unowned_target` | id de repo registrado |
| `closeout_test_patterns` | lista de globs |

## 9. Tags sembrados

Al inicializar un desk se declaran estos espacios de nombres: `artifact`, `domain` (jerárquico, anclado a los
cruces), `host` (máquina donde se ejecuta y valida la tarea), `layer` (jerárquico), `owner` (persona
responsable de la tarea), `source`, `system` (jerárquico), `topic` (jerárquico) y `workspace`. Cada uno tiene
definición, cuándo usarlo y cuándo no, y ejemplos. En un espacio jerárquico el valor usa `.` como separador
(`domain:a.b.c`).

## 10. Otros formatos

- **Cita de un átomo desde el código:** un comentario `# Atom: atom-<slug>` (el id cumple
  `^atom-[a-z0-9-]+$`). El reporte de citas puede registrar cada cita como una relación `cited_by` en
  `desk/citations/`.
- **Issue:** un Markdown libre en `desk/drawer/issues/`. Su estado se lee del frontmatter (`status:`), de una
  sección `## Status` o de una línea `Status: <palabra>` cerca del principio. Cerrar reescribe el estado y
  agrega una sección `## Resolution` con el motivo.
- **Selectores:** id exacto, nombre de archivo, stem del archivo o una ruta `desk/…`; donde se admite, también un
  prefijo único del id. El nombre exacto gana sobre el prefijo.
- **`revision` de las vistas:** en la tarea es el ETag que da la plataforma para esa vista del documento. En una
  nota del inbox es el sha256 de los bytes del archivo.
- **Skill generada:** `.claude/skills/deskops-workflow/references/deskops-cli.md`.

## 11. Reglas sembradas

Estas son las 19 reglas que se instalan en cada desk. Son el texto completo de las compuertas: una reconstrucción
las copia tal cual. El mensaje de cada una está en [ciclo-de-vida.md](ciclo-de-vida.md).

**`rule-activation-task-aggregate`** · `model <= TaskAggregateDoc` · error · on_transition · donde `current_node = "ritual-execution"`

```
all(depends_on: status = "closed")
```

**`rule-activation-task-code`** · `model <= TaskCodeDoc` · error · on_transition · donde `current_node = "ritual-execution"`

```
any(^subject: anchor_state = "intact" and verdict = "accepted" and kind = "preflight" and engine != "human") and any(^subject: anchor_state = "intact" and verdict = "accepted" and kind = "bundle" and engine != "human") and all(depends_on: status = "closed")
```

**`rule-activation-task-debug`** · `model <= TaskDebugDoc` · error · on_transition · donde `current_node = "ritual-execution"`

```
any(^subject: anchor_state = "intact" and verdict = "accepted" and kind = "preflight" and engine != "human") and any(^subject: anchor_state = "intact" and verdict = "accepted" and kind = "reproduction") and all(depends_on: status = "closed")
```

**`rule-activation-task-decision`** · `model <= TaskDecisionDoc` · error · on_transition · donde `current_node = "ritual-execution"`

```
any(^subject: anchor_state = "intact" and verdict = "accepted" and kind = "owner") and all(depends_on: status = "closed")
```

**`rule-activation-task-docs`** · `model <= TaskDocsDoc` · error · on_transition · donde `current_node = "ritual-execution"`

```
any(^subject: anchor_state = "intact" and verdict = "accepted" and kind = "preflight" and engine != "human") and all(depends_on: status = "closed")
```

**`rule-activation-task-external`** · `model <= TaskExternalDoc` · error · on_transition · donde `current_node = "ritual-execution"`

```
any(^subject: anchor_state = "intact" and verdict = "accepted" and kind = "preflight" and engine != "human") and all(depends_on: status = "closed")
```

**`rule-activation-task-refactor`** · `model <= TaskRefactorDoc` · error · on_transition · donde `current_node = "ritual-execution"`

```
any(^subject: anchor_state = "intact" and verdict = "accepted" and kind = "goldens")
```

**`rule-adr-owner-receipt`** · `model <= AtomAdrDoc` · error · on_check

```
any(^subject: kind = "owner" and verdict = "accepted" and anchor_state = "intact")
```

**`rule-adr-supersedes`** · `model <= AtomAdrDoc` · error · on_check · donde `status = "accepted"`

```
none(^supersedes: status = "accepted")
```

**`rule-closeout-alert-implicit-code`** · `model <= TaskDoc` · alert · on_write

```
has(task_type) or nonempty(closeout_evidence)
```

**`rule-closeout-alert-pill-graduation`** · `model <= TaskDoc` · alert · on_write

```
not nonempty(pills) or any(references: model <= AtomDoc)
```

**`rule-closeout-implicit-code`** · `model <= TaskDoc` · error · on_transition · donde `current_node = "ritual-closeout"`

```
has(task_type) or nonempty(closeout_evidence) or (any(^subject: kind = "evidence" and fact = "tests" and anchor_state = "intact" and verdict = "accepted") and any(^subject: kind = "evidence" and fact = "commit" and anchor_state = "intact" and verdict = "accepted") and (any(^subject: kind = "evidence" and fact = "atom" and anchor_state = "intact" and verdict = "accepted") or any(^subject: kind = "evidence" and fact = "materialization" and anchor_state = "intact" and verdict = "accepted")))
```

**`rule-closeout-task-aggregate`** · `model <= TaskAggregateDoc` · error · on_transition · donde `current_node = "ritual-closeout"`

```
any(^subject: kind = "evidence" and fact = "commit" and anchor_state = "intact" and verdict = "accepted")
```

**`rule-closeout-task-code`** · `model <= TaskCodeDoc` · error · on_transition · donde `current_node = "ritual-closeout"`

```
any(^subject: kind = "evidence" and fact = "tests" and anchor_state = "intact" and verdict = "accepted") and any(^subject: kind = "evidence" and fact = "commit" and anchor_state = "intact" and verdict = "accepted") and (any(^subject: kind = "evidence" and fact = "atom" and anchor_state = "intact" and verdict = "accepted") or any(^subject: kind = "evidence" and fact = "materialization" and anchor_state = "intact" and verdict = "accepted"))
```

**`rule-closeout-task-debug`** · `model <= TaskDebugDoc` · error · on_transition · donde `current_node = "ritual-closeout"`

```
any(^subject: kind = "evidence" and fact = "tests" and anchor_state = "intact" and verdict = "accepted") and any(^subject: kind = "evidence" and fact = "commit" and anchor_state = "intact" and verdict = "accepted") and (any(^subject: kind = "evidence" and fact = "atom" and anchor_state = "intact" and verdict = "accepted") or any(^subject: kind = "evidence" and fact = "materialization" and anchor_state = "intact" and verdict = "accepted"))
```

**`rule-closeout-task-decision`** · `model <= TaskDecisionDoc` · error · on_transition · donde `current_node = "ritual-closeout"`

```
any(^subject: kind = "evidence" and fact = "commit" and anchor_state = "intact" and verdict = "accepted") and any(^subject: kind = "evidence" and fact = "document" and anchor_state = "intact" and verdict = "accepted")
```

**`rule-closeout-task-docs`** · `model <= TaskDocsDoc` · error · on_transition · donde `current_node = "ritual-closeout"`

```
any(^subject: kind = "evidence" and fact = "commit" and anchor_state = "intact" and verdict = "accepted") and any(^subject: kind = "evidence" and fact = "document" and anchor_state = "intact" and verdict = "accepted")
```

**`rule-closeout-task-external`** · `model <= TaskExternalDoc` · error · on_transition · donde `current_node = "ritual-closeout"`

```
any(^subject: kind = "evidence" and fact = "external" and anchor_state = "intact" and verdict = "accepted")
```

**`rule-closeout-task-refactor`** · `model <= TaskRefactorDoc` · error · on_transition · donde `current_node = "ritual-closeout"`

```
any(^subject: kind = "goldens" and anchor_state = "intact" and verdict = "accepted")
```

## 12. Cola, notas, fases y registro

- **Cola:** `runs/queue/{pending,running,done,failed}/<job>.json`, más `runs/queue/logs/`. Un trabajo tiene
  `id`, `kind`, `task_id`, `transition` y los datos de su tipo. Pasa de una carpeta a otra con un rename
  atómico. Un trabajo que queda en `running` sin proceso vivo pasa a `failed`, y se deja una nota en el inbox.
  Los tipos sembrados corren `deskops dispatch start executor|tester --task "$DESKOPS_TASK_ID" --root
  "$DESKOPS_ROOT"` y `deskops dispatch reap …` por `sh -c`, con las variables `DESKOPS_TASK_ID` y
  `DESKOPS_ROOT`.
- **Nota del inbox:** `desk/inbox/<AAAAMMDD-HHMMSS>-<kind>-<slug del título>.md`. Su id es el nombre del archivo
  sin extensión, y con eso se selecciona.
- **Asuntos de los commits del sistema:** cierre `closeout: <tarea>` (o `closeout: <a>+<b>` si cierra varias);
  diferido `desk(drawer): defer <tarea> [skip ci]`; registro de una tarea `desk: registra <tarea>`; nota
  entregada `desk: nota <nota> para <repo> [skip ci]`; run `run: <agentes>`. El commit de fase lo escribe una
  persona: solo se pide que sea uno, aparte y descriptivo.
- **Fase:** `{id, tasks, integration: {validation: [comandos], closing_commit}}`. Las tareas de una fase son las
  que la nombran en su campo `phase`. La lista `tasks` de la fase solo se lee en boards viejos.
- **Registro del ecosistema:** una carpeta de desk aparte, que es el registro (por defecto
  `~/setup/desk/registry`, o la que diga la variable `DESKOPS_ECOSYSTEM_REGISTRY`). Registrar un repo escribe ahí
  su `RepositoryDoc` y la registra en ese store.

## 13. Lo que la reconstrucción decide sola

Esto no hace falta copiarlo: no cambia el comportamiento que se ve desde afuera. Una reconstrucción elige lo
suyo mientras respete la propiedad que se indica.

| Detalle | Propiedad que hay que respetar |
|---|---|
| Cómo se normaliza el texto de un campo antes de hashearlo | Cambiar un campo del contrato invalida el recibo, y cambiar uno de fuera del contrato no lo invalida. |
| El texto de los prompts del revisor y el orden de los bloques de entrada | El revisor no tiene herramientas ni historia, y su salida trae reformulación, ambigüedades con cita textual, plan sin ejecutar y lo que queda para después. |
| Cómo se lee la salida del revisor | El veredicto no lo decide el modelo: lo dispone una persona o el coordinador, con un motivo. Una llamada que falla no deja un recibo aceptado. |
| La numeración `<n>` de los recibos | Es única por tarea y tipo de recibo, y un recibo nuevo nunca pisa uno anterior. |
| El esquema JSON detallado de cada vista | Los campos de [superficies.md](superficies.md), un número de contrato que cambia cuando se rompe la compatibilidad y un `errors` por referencia no resuelta. |
| Cómo se reconoce un commit en las referencias | Basta un sha que git resuelva y que sea ancestro de HEAD. |
| Los patrones de test por defecto | Se reconocen los tests del lenguaje principal del repo, y el repo puede declarar otros. |
