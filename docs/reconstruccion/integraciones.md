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
- **Commits verificables:** las evidencias `commit` y `resolved-by` exigen un commit que exista y sea ancestro de
  HEAD.

## Agentes

- **Runtimes de despacho:** `scion` (un contenedor por agente, con proyecto, plantillas y harness) o `paseo` (un
  daemon local con proveedor, modelo y modo). Se elige en la configuración, con ajustes por rol (ejecutor,
  tester).
- **Roles y perfiles:** el rol dice qué agente lanzar. El perfil traduce eso a los flags del binario (pi,
  claude, codex, opencode). Un runtime nuevo es un perfil nuevo, sin programar.
- **Prompt del agente:** se arma desde la vista de la tarea: la tarea, sus ritos, pills, átomos y archivos.
- **Revisores en frío:** se lanzan como procesos nuevos, sin historia ni herramientas, con un modelo barato. Su
  respuesta queda como recibo pendiente hasta que alguien lo dispone. Existe un revisor de prueba que no usa
  modelos, para tests.
- **Supervisión:** el sistema puede listar los agentes vivos de la máquina (en un multiplexor de terminal) y
  esperar a que un agente termine o se bloquee, sin avanzar el desk por su cuenta.
- **Límite de memoria:** despachar y correr trabajos de la cola se frena si la máquina no tiene memoria libre
  suficiente.

## Otros repos (ecosistema)

- **Registro de repos:** una lista canónica de los repos del ecosistema, con su ruta, su estado y qué rutas y
  temas posee. Con ella se contesta quién es dueño de algo y se resuelve a quién mandarle una nota.
- **Mensajería:** una nota se escribe y se commitea en el desk del repo destino. La identidad de cada desk sale
  de su configuración. Si el destino lo configura, se despierta un agente "identidad" de ese desk para que la
  atienda.
- **Stores federados:** el store de cada desk puede enlazar otros stores (por ejemplo, el de un repo que define
  modelos compartidos) para resolver referencias cruzadas.

## La máquina

- **Cola de trabajos:** tipos de trabajo declarados (comando, timeout, códigos de reintento), encolados y
  corridos de a uno o todos, según la memoria libre (MemAvailable y presión de memoria).
- **Tests dirigidos:** a partir del diff de git, elegir y correr solo los tests de lo que cambió. Deja un recibo.
- **Suites en otros lenguajes:** un repo cuya suite no es Python declara su evidencia de tests con un test que
  corre esa suite, o con patrones de archivos de test en la configuración.
