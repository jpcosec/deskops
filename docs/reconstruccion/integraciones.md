# Integraciones: con qué habla deskops

## Git

- **El desk se versiona con el código.** El sistema no tiene base de datos aparte: la fuente de verdad son los
  archivos versionados. Lo derivado (índices, cachés, instantáneas del grafo) no se versiona y se reconstruye.
- **Commits hechos por el sistema:** el cierre de una tarea, el de una fase, la nota que llega a un repo y el run
  de un despacho. Cada uno agrega **solo los archivos que escribió**, nunca otros cambios sin commitear del repo.
  El commit de cierre lleva trailers con la tarea y el run.
- **Ramas y copias de trabajo por agente:** despachar crea una rama y un `worktree` propios para cada agente.
  Cosechar los borra cuando están limpios, aunque tengan submódulos. Una rama cuenta como integrada si su
  contenido ya está en la base, aunque haya entrado por squash.
- **Integración:** en una copia limpia, aplicar, correr la suite completa con un lock de tests y empujar directo
  a la rama o abrir un PR (configurable). Si la suite falla, no se empuja nada.
- **Conflictos de merge:** el repo instala un merge driver de la plataforma para los archivos del store, para que
  dos ramas que tocan el desk se fusionen sin conflictos falsos.
- **Borrados declarados:** el último paso de un documento de ejecución es su borrado, y el commit que lo hace
  dice qué se borró, por qué y con qué verbo. Por eso el desk es de archivos versionados y no de filas en una
  tabla.
- **Commits verificables:** las evidencias `commit` y `resolved-by` exigen un commit que exista y sea ancestro de
  HEAD.

## Agentes

- **Runtimes de despacho:** `scion` (un contenedor por agente, con proyecto, plantillas y harness) o `paseo` (un
  daemon local con proveedor, modelo y modo). Se elige en la configuración, con ajustes por rol (ejecutor,
  tester).
- **Roles y perfiles:** el rol dice qué agente lanzar. El perfil traduce eso a los flags del binario (pi,
  claude, codex, opencode). Un runtime nuevo es un perfil nuevo, sin programar.
- **Prompt del agente:** se arma desde la vista de la tarea: la tarea, sus ritos, pills, átomos (de specIR) y archivos.
- **Revisores en frío:** se lanzan como procesos nuevos, sin historia ni herramientas, con un modelo barato. Su
  respuesta queda como recibo pendiente hasta que alguien lo dispone. Existe un revisor de prueba que no usa
  modelos, para tests.
- **Supervisión:** el sistema puede listar los agentes vivos de la máquina (en un multiplexor de terminal) y
  esperar a que un agente termine o se bloquee, sin avanzar el desk por su cuenta.
- **Límite de memoria:** despachar y correr trabajos de la cola se frena si la máquina no tiene memoria libre
  suficiente.

### Contrato entre deskops y el runtime (desde la reescritura)

deskops prepara y registra; el runtime lanza, supervisa y cosecha. Lo que hoy hace deskops entre medio
(lanzar el contenedor o el proceso, esperar, reintentar, integrar la rama, la cola de trabajos y el límite de
memoria) pasa al runtime.

**Lo que deskops entrega** al pedir un run, como una carpeta `runs/subagents/<run>/` commiteada:

| Archivo | Qué es |
|---|---|
| `run.md` | El `RunDoc` con `outcome: in_progress`, `intent_at`, `task_id`, `role_id`, `kind`, `run_dir`. |
| `prompt.md` | El prompt armado desde la vista de la tarea: la tarea, sus ritos, pills, átomos (de specIR) y archivos. |
| `request.json` | `{task_id, role, agent, branch, worktree, runtime_profile, validation: [argv], limits: {max_turns, max_duration}}`. |

El nombre del agente, la rama (`deskops/<agente>`) y la copia de trabajo siguen las reglas de
[formato.md §7](formato.md#7-despacho).

**Lo que el runtime devuelve**, escribiendo en la misma carpeta y sin tocar el resto del desk:

| Archivo | Cuándo | Qué es |
|---|---|---|
| `started.json` | al ver al agente vivo | `{external_ref, dispatch_confirmed_at, pane_id}` |
| `result.json` | al terminar | `{outcome: success\|failure\|aborted, ended_at, limits_exceeded_reason, branch_head, session_path, session_sha256}` |

deskops lee esos dos archivos y completa el `RunDoc` (`deskops dispatch status <run>` o al cerrar). El cierre
enlaza el run con los trailers de [formato.md](formato.md). Si `result.json` no aparece, el run queda
`in_progress`: deskops no adivina, solo informa.

**Qué decide cada uno:**

| Decisión | Quién |
|---|---|
| Qué tarea, qué rol, qué prompt, qué validación | deskops |
| Cuándo lanzar (memoria libre, un agente por tarea, reintentos, cola) | runtime |
| Cómo correr el agente (contenedor, harness, modelo, flags) | runtime, desde el perfil |
| Integrar la rama del agente | runtime, o una persona; deskops solo cierra la tarea con la evidencia |
| Avanzar la tarea en el ciclo de vida | deskops, nunca el runtime |

## Otros repos (ecosistema)

- **Registro de repos:** una lista canónica de los repos del ecosistema, con su ruta, su estado y qué rutas y
  temas posee. Con ella se contesta quién es dueño de algo y se resuelve a quién mandarle una nota.
- **Mensajería:** una nota se escribe y se commitea en el desk del repo destino. La identidad de cada desk sale
  de su configuración. Si el destino lo configura, se despierta un agente "identidad" de ese desk para que la
  atienda.
- **specIR:** dueño del conocimiento estable. El conocimiento transitorio de deskops fluye a él al graduar una
  pill, y specIR manda una nota al inbox cuando detecta deriva (ver [a-specir.md](a-specir.md) §3). El contrato
  exacto está por acordar.
- **Stores federados:** el store de cada desk puede enlazar otros stores (por ejemplo, el de un repo que define
  modelos compartidos) para resolver referencias cruzadas.

## La máquina

- **Cola de trabajos:** tipos de trabajo declarados (comando, timeout, códigos de reintento), encolados y
  corridos de a uno o todos, según la memoria libre (MemAvailable y presión de memoria).
- **Tests dirigidos:** a partir del diff de git, elegir y correr solo los tests de lo que cambió. Deja un recibo.
- **Suites en otros lenguajes:** un repo cuya suite no es Python declara su evidencia de tests con un test que
  corre esa suite, o con patrones de archivos de test en la configuración.

## Decisiones abiertas (2026-12-16)

Propuestas conversadas con JP, sin decidir ni implementar. El principio común: **deskops declara, el sistema externo ejecuta, y el resultado vuelve como evento**, no como algo que deskops sale a preguntar ni que una persona cierra a mano.

### Git
- **Hoy:** git es la autoridad (árbol más historia). Cada tarea cierra con su propio commit, con trailers de tarea y modo de cierre, y el archivo de la tarea se borra porque el pasado queda en git. El desk se edita directo en `main`; el código va en worktrees y entra con squash.
- **Lo que falla:** solo el 24% de los commits de los últimos 60 días está ligado a una tarea. Git y el desk están conectados en una sola dirección (la tarea apunta al commit).
- **Propuesta:** que un commit sin tarea, o un PR integrado, genere un evento que deskops vea (una tarea que se cierra sola, o una nota que pide tarea), en vez de un `resolved-by` a mano.

### Scion
- **Hoy:** el contrato está en `atom-scion-coordinator-progresses-authorized-work`: despacho con nombre determinista y etiquetas (tarea, huella del contrato, rol, intento), un RunDoc antes de lanzar, tester independiente, cierre por deskops.
- **Lo que falla:** el ciclo no se cierra. 570 de 629 RunDoc quedaron "en curso" para siempre; R7 espera que `setup` defina el contrato del runtime.
- **Propuesta:** deskops declara qué hay que correr; scion lo corre; el estado de la corrida (corriendo, esperando, trabada, terminada) vuelve como evento y actualiza el RunDoc.
