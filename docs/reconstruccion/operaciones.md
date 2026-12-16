# Operaciones: qué se puede hacer

Las operaciones se agrupan por **intención**. Para cada intención dice qué entra, qué efecto observable deja y
cómo falla. Al final hay un índice con los 136 comandos actuales, si escriben y si están en el MCP.

**Reglas que valen para todas:**

- Toda operación recibe la raíz del repo (por defecto, la carpeta actual) y trabaja sobre su desk.
- Las que escriben lo hacen **en una transacción**: o se aplica todo y queda válido, o no se aplica nada. Un
  error nombra la regla que falló y, cuando existe, el comando que lo arregla.
- Las salidas tienen formato texto para humanos y JSON para máquinas.
- Las operaciones no hacen commit por su cuenta, salvo las que lo dicen: cierre, mensajería (el commit de la
  nota en el repo destino) y despacho (el run).
- Los documentos se seleccionan por id, por `Tipo:id` o por un prefijo único. Un selector ambiguo falla y lista
  los candidatos.

## Orientarse

- **Estado y salud del desk:** qué tareas hay, qué está roto y cómo se repara. Lo seguro se repara solo; lo
  demás se informa.
- **¿Qué sigue con esta tarea?** El nodo actual, las acciones del rito, qué compuerta falta para avanzar y, si
  se pide, el grafo. No cambia nada.
- **Listar y mostrar** cualquier tipo de documento, con filtros por campos y por tags. Por ejemplo, las tareas
  se filtran por `tag:owner:<nombre>` para ver las de un responsable.
- **Vistas** listas para una UI: board, tarea, cajón, inbox y agentes (ver [superficies.md](superficies.md)).
- **Dueño:** qué repo del ecosistema es dueño de una ruta o de un tema.

## Crear y editar

- **Crear** cualquier tipo de documento con sus campos obligatorios. Crear una tarea exige objetivo, alcance,
  camino de implementación, criterio de terminado, validación y la evidencia de cierre (directamente o a través
  del tipo). La tarea se puede escribir desde un ítem del cajón (y guarda de cuál salió) o desde un YAML.
  Falla si falta un campo, si la evidencia no está declarada o si un tag usa un espacio de nombres no declarado.
- **Editar un campo** de un documento, con el valor validado contra su tipo. No se pueden editar los campos del
  ciclo de vida de una tarea.
- **Ligar una pill** a una tarea.
- **Átomos:** crear desde una fuente (una pill, un hallazgo del grafo, un diagrama) conservando la procedencia;
  partir; fusionar uno en otro reescribiendo las referencias entrantes; borrar, solo si nadie lo referencia;
  validar; reordenar en carpetas por el eje de tags; informar citas desde el código. **Protoátomos y dominios:**
  capturar un protoátomo, escribir el cruce de un dominio, ver el árbol y tipar un protoátomo en otro modelo.
- **Declarar un espacio de nombres de tags**, con su significado y cuándo usarlo y cuándo no.
- **Reemplazar texto** en un archivo del desk que no tiene verbo propio, y **retirar** un documento obsoleto con
  su motivo.
- **Configuración:** fijar una clave de la configuración compartida o de la local, validada.

## Mover una tarea

- **Avanzar:** toma la única transición que se cumple desde el nodo actual (ver
  [ciclo-de-vida.md](ciclo-de-vida.md)). Si la compuerta falla, la tarea no se mueve y el sistema nombra qué falta.

## Revisar

- **Preflight:** manda la tarea sola a un revisor barato y aislado y deja un recibo pendiente con su respuesta.
- **Bundle:** lo mismo, con la tarea y todo su contexto.
- **Nodo:** revisa los nodos de un plan del cajón (su contrato, sus vecinos, sus compuertas).
- **Documento:** revisa cualquier documento con sus vecinos a un salto.
- **Registrar** un recibo sin modelo, a partir de evidencia del operador: reproduction, goldens, owner,
  preflight o bundle.
- **Disponer:** escribir el veredicto (aceptado, rechazado, incompleto) y su motivo en un recibo pendiente.
- **Estado:** compara las entradas actuales con las de los recibos y dice cuáles quedaron viejos. No llama a
  ningún modelo.

## Cerrar e integrar

- **Verificar el cierre:** comprueba la evidencia declarada, escribe los recibos `evidence` e informa "declaró X,
  encontré Y". No hace commit.
- **Cerrar** con commit, resolved-by, supersede, retire o defer (ver la tabla en
  [ciclo-de-vida.md](ciclo-de-vida.md#cierre-y-evidencia)).
- **Integrar** una tarea cerrada o una fase: en una copia limpia corre las compuertas y la suite completa, y
  empuja a la rama de integración (directo o con PR). Avanza la rama remota si mientras tanto solo entraron
  commits del desk.
- **Cajón:** quitar un ítem (un archivo, un issue con sus adjuntos o un plan entero) con su motivo. **Issues:**
  cerrar con motivo.

## Despachar agentes

- **Lanzar** el ejecutor o el tester de una tarea por el runtime configurado. Crea una rama y una copia de
  trabajo propias, arma el prompt desde la vista de la tarea, escribe el run con la intención y lo commitea.
  El tester espera a que la rama del ejecutor esté integrada. Solo frena si no hay memoria suficiente en la
  máquina o si la tarea ya tiene un agente.
- **Cosechar** (reap): detiene y borra los agentes que terminaron. Integra la rama del ejecutor si su contenido
  ya está en la base (también cuando entró por squash), borra la copia de trabajo limpia y encola al tester.
- **Registrar** un run lanzado por fuera del despacho, y **listar** los runs.
- **Plantillas y roles:** generar la plantilla de agente del runtime a partir de un rol y un perfil; instalar
  los prompts de rol como archivos del agente; comparar lo instalado con lo generado (deriva).
- **Espacio de terminal** del desk: iniciarlo, enfocarlo, ver su estado, cerrarlo, esperar a que un agente
  termine y listar los agentes vivos de la máquina.

## Mensajería entre repos

- **Enviar** una nota (unclear, suggestion o alert) al desk de otro repo del registro, o a "lo que nadie
  tiene". La nota se escribe y se commitea en el repo destino, y si ese desk lo tiene configurado, se despierta
  su agente identidad.
- **Listar, leer y reconocer** las notas recibidas. Reconocer pide un motivo.
- **Despertar** a mano la identidad del desk por una nota (falla con un código propio si la memoria de la
  máquina no alcanza).
- **Promover una nota al cajón** como candidata (borra la nota). No es el camino para una nota que es trabajo:
  ese camino es crear la tarea, referenciar la nota y reconocerla.

## Cola de trabajos de la máquina

- **Encolar** un trabajo de un tipo declarado; **listar** por estado; **correr** uno o todos, solo si hay
  memoria libre suficiente. Un trabajo que termina con un código de reintento queda pendiente para la próxima
  corrida.

## Ecosistema de repos

- **Registrar** un repo en el registro del ecosistema (con su ruta explícita si hace falta), **quitarlo** y
  preguntar **quién soy**.

## Salud y mantenimiento

| Operación | Ámbito | Qué escribe |
|---|---|---|
| **Bootstrap** | La máquina, una vez | Instala o repara la plataforma y registra los tipos de deskops en el store global del usuario. |
| **Inicializar** (`init`) | Un repo, una vez | Crea `.sldb/` (store, tipos, espacios de tags, grafo del proyecto) y la estructura del desk: config, board, los 4 ritos del ciclo, el grafo del ciclo de vida, las reglas, el perfil del revisor por defecto y el merge driver. Solo crea lo que falta. |
| **Instalar el desk** (`desk install`) | Un repo | Solo la estructura mínima de `desk/`, sin store. |
| **Actualizar el desk** (`desk update`) | Un repo inicializado | Informa la divergencia entre el desk, los tipos y el store. Con `--apply` la repara: reescribe las semillas del sistema (ciclo de vida, reglas) que difieran y registra lo que falte. Una segunda corrida no cambia nada. |
| **Migrar el desk** (`desk migrate`) | Un desk viejo o parcial | Lo adopta en el contrato actual sin borrar nada. |

La estructura inicial es una **declaración del sistema** (carpetas, documentos semilla y su contenido) que
la plataforma aplica. No es código.
- **Doctor:** detecta y repara estados rotos comunes.
- **Grafo:** construir la instantánea del grafo del desk, ver los vecinos de un nodo, informar referencias
  colgantes y escribir hallazgos de "reflexión" para revisar.
- **Tags:** quitar de los documentos los tags que su tipo ya implica (simulación por defecto).
- **Tests dirigidos:** elegir por el diff de git los tests de lo que cambió, correrlos y dejar un recibo.

## Índice de comandos

`Escribe` = cambia el desk o el repo. `MCP` = está expuesto como herramienta del MCP de uso diario: esta columna
es la lista de los 83. Los demás son de administración o de instalación.

### Orientarse y consultar

| Comando | Escribe | MCP | Qué hace |
|---|---|---|---|
| `deskops about` |  |  | Print a short overview of deskops and its first-use commands. |
| `deskops atoms list` |  | sí | Deprecated alias for `deskops list atoms`; list all atoms. |
| `deskops atoms show` |  | sí | Deprecated alias for `deskops show atom`; show an atom. |
| `deskops atoms tree` |  | sí | Show the domain tree: crossroads and the documents hanging from them. |
| `deskops faq` |  |  | Browse the first-use FAQ by question. |
| `deskops graph missing` |  | sí | Report missing graph targets and dangling declared references. |
| `deskops graph neighbors` |  | sí | Show incoming and outgoing neighbors for one graph node. |
| `deskops issue list` |  | sí | List desk issues with id, status and title. |
| `deskops list atoms` |  | sí | List atoms. |
| `deskops list boards` |  | sí | List boards. |
| `deskops list faq-docs` |  |  | List faq-docs. |
| `deskops list inbox-notes` |  | sí | List inbox-notes. |
| `deskops list materializations` |  |  | List materializations. |
| `deskops list pills` |  | sí | List pills. |
| `deskops list repositories` |  |  | List repositories. |
| `deskops list reviews` |  | sí | List reviews. |
| `deskops list rituals` |  | sí | List rituals. |
| `deskops list roles` |  |  | List roles. |
| `deskops list runtime-profiles` |  |  | List runtime-profiles. |
| `deskops list steps` |  | sí | List steps. |
| `deskops list tasks` |  | sí | List actionable tasks. |
| `deskops message list` |  | sí | List received messages. |
| `deskops message read` |  | sí | Read one received message. |
| `deskops next` |  | sí | Show the next valid workflow action for a task without mutating it. |
| `deskops owner` |  |  | Print the id of the repo that owns a path or a topic. |
| `deskops queue list` |  | sí | List queued jobs grouped by state. |
| `deskops repo whoami` | sí |  | Print the canonical project identity for the current repository. |
| `deskops review status` |  | sí | Compare current inputs with recorded reviews without calling the model. |
| `deskops runs list` |  | sí | List the run index of this checkout, newest first. |
| `deskops show atom` |  | sí | Show one atom by selector. |
| `deskops show board` |  | sí | Show one board by selector. |
| `deskops show faq-doc` |  |  | Show one faq-doc by selector. |
| `deskops show inbox-note` |  | sí | Show one inbox-note by selector. |
| `deskops show materialization` |  |  | Show one materialization by selector. |
| `deskops show pill` |  | sí | Show one pill by selector. |
| `deskops show repository` |  |  | Show one repository by selector. |
| `deskops show review` |  | sí | Show one review by selector. |
| `deskops show ritual` |  | sí | Show one ritual by selector. |
| `deskops show role` |  |  | Show one role by selector. |
| `deskops show runtime-profile` |  |  | Show one runtime-profile by selector. |
| `deskops show step` |  | sí | Show one step by selector. |
| `deskops show task` |  | sí | Show one actionable task by selector. |
| `deskops status` |  | sí | Deprecated alias for `deskops doctor`. |
| `deskops view agents` |  | sí | Agents view: live Herdr workers and the latest runs of runs/subagents/index.jsonl. |
| `deskops view board` |  | sí | Board view: one column per lifecycle node with task cards, gates, closeout evidence, pills and atoms. |
| `deskops view drawer` |  | sí | Drawer view: deferred tasks in desk/drawer/tasks with excerpt and the add task --from-drawer command. |
| `deskops view inbox` |  | sí | Inbox view: notes in desk/inbox with sender, target, date, ack state and body. |
| `deskops view task` |  | sí | Task view: the board card plus the TaskDoc sections, next actions and the advance revision. |

### Crear y editar documentos

| Comando | Escribe | MCP | Qué hace |
|---|---|---|---|
| `deskops add atom` | sí | sí | Create an atom artifact. |
| `deskops add board` | sí | sí | Create a board artifact. |
| `deskops add faq-doc` | sí |  | Create a faq-doc artifact. |
| `deskops add inbox-note` | sí | sí | Create an inbox-note artifact. |
| `deskops add materialization` | sí |  | Create a materialization artifact. |
| `deskops add pill` | sí | sí | Create a pill artifact. |
| `deskops add repository` | sí |  | Create a local repository artifact doc; use 'deskops repo register' for canonical ecosystem registration. |
| `deskops add ritual` | sí | sí | Create a ritual artifact. |
| `deskops add role` | sí |  | Create a role artifact. |
| `deskops add runtime-profile` | sí |  | Create a runtime-profile artifact. |
| `deskops add step` | sí | sí | Create a step artifact. |
| `deskops add task` | sí | sí | Create an actionable task bundle. |
| `deskops atoms add-namespace` | sí |  | Declare an atom tag namespace, with its meaning and use, in .sldb/store.yaml. |
| `deskops atoms citations` | sí | sí | Scan the code -> atom citations of the versioned files: report broken citations and atoms no file cites, and record them in the graph. |
| `deskops atoms create` | sí | sí | Create one atom from a pill, graph finding, or diagram source while preserving exact provenance. |
| `deskops atoms crossroad` | sí | sí | Write the crossroad of a domain path: the mandatory parent that describes what hangs below it. |
| `deskops atoms delete` | sí | sí | Delete one atom after checking inbound references. |
| `deskops atoms merge` | sí | sí | Merge one source atom into an existing target atom while rewriting inbound references. |
| `deskops atoms proto` | sí | sí | Create a protoatom: a free atom with a title, content and tags. |
| `deskops atoms reorganize` | sí |  | Move atoms into folders derived from the configured atom_folder_axis tag namespace. Idempotent. |
| `deskops atoms type` | sí | sí | Type a protoatom into another sldb model, keeping the protoatom as a redirect stub. |
| `deskops atoms validate` |  | sí | Validate one atom or all atoms for lifecycle safety checks. |
| `deskops bind pill` | sí | sí | Bind one pill to one task. |
| `deskops config set` | sí |  | Set one dotted key in desk/config.local.json (--local) or desk/config.json (--shared), validated as a DeskConfig. |
| `deskops desk replace` | sí | sí | Replace an exact substring in one desk file that has no modeled edit verb. |
| `deskops edit atom` | sí | sí | Edit one atom field. |
| `deskops edit board` | sí | sí | Edit one board field. |
| `deskops edit faq-doc` | sí |  | Edit one faq-doc field. |
| `deskops edit inbox-note` | sí | sí | Edit one inbox-note field. |
| `deskops edit materialization` | sí |  | Edit one materialization field. |
| `deskops edit pill` | sí | sí | Edit one pill field. |
| `deskops edit repository` | sí |  | Edit one repository field. |
| `deskops edit review` | sí |  | Edit one review field. |
| `deskops edit ritual` | sí | sí | Edit one ritual field. |
| `deskops edit role` | sí |  | Edit one role field. |
| `deskops edit runtime-profile` | sí |  | Edit one runtime-profile field. |
| `deskops edit step` | sí | sí | Edit one step field. |
| `deskops edit task` | sí | sí | Edit one task field. |
| `deskops queue job set` | sí |  | Set one field (run, timeout, retry_exit_codes) of a queue job in desk/config.json; an undeclared kind is created and validated as a whole. |
| `deskops retire` | sí | sí | Retire one obsolete desk document that has no dedicated verb, with its reason and refs. |

### Mover una tarea por el ciclo

| Comando | Escribe | MCP | Qué hace |
|---|---|---|---|
| `deskops advance task` | sí | sí | Advance one actionable task through the desk's lifecycle graph. |

### Revisar

| Comando | Escribe | MCP | Qué hace |
|---|---|---|---|
| `deskops review bundle` | sí | sí | Review a task with its full cold bundle (routed rituals, pills, atoms, files). |
| `deskops review dispose` | sí | sí | Write the verdict on one pending review receipt. |
| `deskops review doc` | sí | sí | Cold-review any store document (composed text plus its one-hop neighbours). |
| `deskops review node` | sí | sí | Review the nodes of a drawer dag.yaml (contract, neighbours, and gates). |
| `deskops review preflight` | sí | sí | Review a task from its TaskDoc alone (before dispatch). |
| `deskops review record` | sí | sí | Record a reproduction, goldens, owner, preflight, or bundle receipt from operator evidence (no model call). |

### Cerrar e integrar

| Comando | Escribe | MCP | Qué hace |
|---|---|---|---|
| `deskops closeout commit` | sí | sí | Verify the task's declared closeout evidence, then create the tool-made closing commit, linked to a run evidence directory or marked manual. |
| `deskops closeout defer` | sí | sí | Defer a task to the drawer in one commit, naming a reason and any refs. |
| `deskops closeout resolved-by` | sí | sí | Close a task whose work already entered the history, naming an ancestor commit and a test. |
| `deskops closeout retire` | sí | sí | Remove a task that was already resolved before the ritual lifecycle. |
| `deskops closeout supersede` | sí | sí | Close a task whose subject no longer exists, naming a reason and a resolvable ref. |
| `deskops closeout verify` | sí | sí | Check the closeout evidence the task declared and write its evidence receipts, without committing them; print a structured report. |
| `deskops drawer remove` | sí | sí | Remove one drawer entry (a file, an issue with its assets, or a whole plan directory), its tracking, and its bullets on the drawer board. |
| `deskops integrate` | sí |  | Run the gates of a closed task, or of every closed task in a Board phase (--phase), in a clean copy and push. |
| `deskops issue close` | sí | sí | Close one issue with its reason, keeping the file as the trace. |
| `deskops promote inbox-to-drawer-task` | sí | sí | Promote one inbox note into a deferred drawer task candidate. Warning: this deletes the source note, and it is not the path for notes that are work. A note that is work becomes a task with `deskops add task`, with references to the note, and then `deskops message ack <note>`. |

### Despachar agentes

| Comando | Escribe | MCP | Qué hace |
|---|---|---|---|
| `deskops dispatch reap` | sí | sí | Stop and delete the finished agents of a task. |
| `deskops dispatch start` | sí | sí | Launch the executor or tester of a task through its runtime (scion or paseo). |
| `deskops drift check` |  |  | Compare rendered role-agent output to installed files. |
| `deskops materialize` | sí |  | Render tracked desk role prompts into installed pi-agent files, or one atom.adr as Markdown (--adr). |
| `deskops runs register` | sí | sí | Append one run launched outside dispatch to runs/subagents/index.jsonl. |
| `deskops runtime attach` |  |  | Focus this desk's Herdr Space. |
| `deskops runtime init` | sí |  | Initialize or reuse this desk's Herdr Space. |
| `deskops runtime status` |  |  | Show this desk's Herdr Space. |
| `deskops runtime stop` | sí |  | Close this desk's Herdr Space. |
| `deskops runtime supervise` |  |  | Block on one agent's Herdr lifecycle and report blocked/done settles without advancing the desk. |
| `deskops runtime template` | sí |  | Materialize a RoleDoc + RuntimeProfileDoc as a Scion agent template (scion-agent.yaml, system-prompt.md, agents.md). |
| `deskops runtime workers` |  |  | List live Herdr agents across all workspaces on this machine. |

### Mensajería entre repos

| Comando | Escribe | MCP | Qué hace |
|---|---|---|---|
| `deskops message ack` | sí | sí | Acknowledge one received message. |
| `deskops message send` | sí | sí | Send a message to a project desk. |
| `deskops message wake` |  | sí | Wake the desk's scion identity for a note (exit 3 when the memory gate blocks). |

### Cola de trabajos de la máquina

| Comando | Escribe | MCP | Qué hace |
|---|---|---|---|
| `deskops queue add` | sí | sí | Enqueue one job of a kind declared in queue_jobs. |
| `deskops queue run` | sí |  | Run at most one pending job (all of them with --all). |

### Ecosistema de repos

| Comando | Escribe | MCP | Qué hace |
|---|---|---|---|
| `deskops repo register` | sí |  | Canonically register a repository in the ecosystem registry and track it in SLDB. |
| `deskops repo remove` | sí |  | Remove a repository from the ecosystem registry so it can be registered again. |

### Salud y mantenimiento del desk

| Comando | Escribe | MCP | Qué hace |
|---|---|---|---|
| `deskops bootstrap` | sí |  | Install or repair sldb and register deskops models in the global store. |
| `deskops desk install` | sí |  | Scaffold a minimal local desk/ surface in a repo. |
| `deskops desk migrate` | sí |  | Adopt a legacy or partial desk into the current non-destructive workspace contract. |
| `deskops desk update` | sí |  | Report and repair divergence between the current desk, its models, and its store. |
| `deskops doctor` | sí | sí | Detect and repair common broken desk states safely. |
| `deskops graph build` | sí |  | Build the KGDB graph snapshot runtime artifact. |
| `deskops graph reflect` | sí |  | Write review-only self-reflection findings for a graph snapshot. |
| `deskops init` | sí |  | Initialize a local .sldb store and scaffold desk/ if needed. |
| `deskops tags migrate` | sí |  | Drop from every document the tags its model already says, repeats and class names (dry run unless --apply). |
| `deskops test targeted` | sí |  | Select by git diff/status the tests of what changed, run them, and leave a receipt. |

### Instalación de superficies

| Comando | Escribe | MCP | Qué hace |
|---|---|---|---|
| `deskops mcp install` | sí |  | Register the stdio `python -m sldb mcp` server (deskops extension) in the client; --dry-run only prints the command. |
| `deskops skill build` | sí |  | Write from the CLI parser and MCP_SURFACE; nothing in that file is hand-written. |