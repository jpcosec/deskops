# Plataforma: lo que deskops necesita debajo

deskops no guarda ni valida nada por su cuenta. Todo lo que es "base de datos de documentos" lo pide a una
plataforma, que hoy es **sldb**, y solo por su API pública (unas 80 funciones distintas, 171 puntos de uso).
Esta página lista esas capacidades como **requisitos**, para decidir entre reconstruir sobre sldb o desde cero.

Columnas:

- **Uso en deskops:** para qué la usa.
- **Desde cero:** qué habría que construir sin sldb.
- **Peso:** cuánto pesa en deskops. *Central*: deskops no funciona sin ella. *Medio*: una función importante
  depende de ella. *Bajo*: se podría quitar o simplificar.

## 1. Documentos tipados

| Capacidad | Uso en deskops | Desde cero | Peso |
|---|---|---|---|
| **Modelo de documento**: un tipo declara sus campos (con descripción), cuáles son obligatorios y sus validadores. | Los 24 tipos del desk. | Pydantic o similar: fácil. | Central |
| **Plantilla de ida y vuelta**: cada campo vive en el frontmatter o en una sección `##` con nombre, y un documento se lee y se reescribe sin perder texto. | Tareas, átomos, pills y ritos legibles a mano y editables por campo. | Un parser y un render de Markdown con marcadores por campo, con garantía de ida y vuelta. Mediano y delicado. | Central |
| **Registro de tipos y plugins**: un paquete registra sus tipos en un store y se descubre por un punto de entrada. | deskops es un plugin; sumar un tipo suma sus verbos del CLI. | Un registro propio: fácil. | Medio |
| **Herencia de tipos y semántica por tipo** (tags implícitos, referencias declaradas). | Los tipos de tarea como subtipos; los tags que no se repiten. | Parte del modelo: fácil o mediano. | Medio |
| **Hash del contrato del documento.** | Saber si un recibo sigue intacto. | Un hash canónico: fácil. | Medio |

## 2. Store

| Capacidad | Uso en deskops | Desde cero | Peso |
|---|---|---|---|
| **Store por repo** (`.sldb/`): solo la declaración se versiona, y el índice derivado se reconstruye. | Cada desk es un store. | Un índice (SQLite) más su reconstrucción. Mediano. | Central |
| **Registrar y quitar documentos, y resolverlos por selector** (id, `Tipo:id`, prefijo). | Todas las operaciones. | Mediano. | Central |
| **Transacciones**: varias escrituras se aplican juntas o no se aplica ninguna. | Toda escritura de deskops; el cierre. | Escritura atómica de archivos más el índice. Mediano y delicado. | Central |
| **Validación al escribir**, por cualquier camino (CLI, API, edición a mano registrada). | La consistencia del ciclo de vida no se puede saltar. | Un hook único de escritura. Mediano. | Central |
| **Selección y filtros** por campos (`--where`) sobre los documentos indexados. | Listados, filtros por tag, vistas. | Un lenguaje de consulta chico. Mediano. | Medio |
| **Reescribir referencias** al mover o fusionar. | Fusionar átomos. | Fácil, con el grafo. | Bajo |
| **Derivados** guardados aparte del contenido. | La instantánea del grafo, los hallazgos de reflexión. | Fácil. | Bajo |
| **Merge driver de git** para los archivos del store. | Ramas paralelas que tocan el desk. | Mediano. | Medio |

## 3. Reglas y grafo

| Capacidad | Uso en deskops | Desde cero | Peso |
|---|---|---|---|
| **Reglas como documentos**, con sujeto, condición, severidad (error o alerta) y momento (al escribir, al revisar, al transicionar). | Las compuertas de activación y de cierre por tipo, el ADR. | Un motor de reglas con su lenguaje de predicados: `all(depends_on: …)`, `any(^subject: …)` (relaciones inversas), `has`, `nonempty`. **Lo más caro.** | Central |
| **Aristas tipadas entre documentos** e índice de aristas (referencias, sujetos, dependencias). | `depends_on`, recibos → tarea, pills, átomos. | Un índice de aristas: mediano. | Central |
| **Transiciones declaradas**: aristas entre nodos con condición y efectos (`sets`, `terminal`). La plataforma dice qué aristas se cumplen, aplica los efectos validados y explica cuál está bloqueada y por qué. | El ciclo de vida entero. | Una máquina de estados sobre el motor de reglas: mediano, si el motor de reglas ya existe. | Central |
| **Grafo del proyecto** (documentos, archivos y aristas declaradas) e instantánea portable. | Vecinos, referencias colgantes, reflexión, la UI. | Mediano. | Medio |
| **Hechos del código y anclas** (qué símbolo hay en qué línea; anclas a código que detectan deriva). | Citas de átomos desde el código, materializaciones. | Un extractor por lenguaje más las anclas. Grande. | Bajo |

## 4. Tags y conocimiento

| Capacidad | Uso en deskops | Desde cero | Peso |
|---|---|---|---|
| **Espacios de nombres de tags declarados**, con su significado, y rechazo de los no declarados. | Todos los documentos; el filtro por responsable (`owner:`). | Fácil. | Medio |
| **Árbol de tags** y carpeta por tag. | El árbol de dominios, átomos en carpetas. | Fácil. | Bajo |

## 5. Ecosistema y servicio

| Capacidad | Uso en deskops | Desde cero | Peso |
|---|---|---|---|
| **Federación de stores**: un store enlaza otros y resuelve referencias entre ellos. | Modelos compartidos entre repos; el registro global. | Grande. | Medio |
| **Vistas declaradas** (`ViewDoc`) que se ejecutan sobre el store. | La vista del inbox. | Mediano. | Bajo |
| **Servidor MCP con extensiones.** | El MCP de deskops. | Un servidor MCP propio (fastmcp): fácil. | Medio |
| **Componer un documento con sus vecinos** para dárselo a un modelo. | Las revisiones `doc` y `bundle`. | Fácil, con el grafo. | Bajo |
| **Inicializar un store desde una declaración** e instalar paquetes de contenido. | `init`, las semillas del desk. | Fácil. | Medio |

## Lectura para la decisión

- Lo que hace a deskops distinto (ciclo de vida, compuertas por tipo, evidencia declarada, recibos atados a
  versiones, revisión en frío, despacho, mensajería) está en [ciclo-de-vida.md](ciclo-de-vida.md) y
  [operaciones.md](operaciones.md). Todo eso es **lógica de deskops sobre cuatro piezas de la plataforma**:
  documentos tipados con ida y vuelta, un store transaccional que valida toda escritura, un motor de reglas
  con predicados sobre relaciones, y transiciones declaradas.
- **Desde cero** hay que construir esas cuatro piezas. El motor de reglas y la plantilla de ida y vuelta son las
  más caras. A cambio, se elige exactamente lo necesario y se pierde la federación, los hechos de código y las
  vistas genéricas, que deskops usa poco.
- **Sobre sldb** esas piezas ya existen y deskops ya es un plugin que solo usa la API pública. El costo es
  depender de la evolución de sldb.
- Si se elige desde cero, se pueden simplificar el lenguaje de predicados (las compuertas usan pocas formas:
  `all`/`any` sobre relaciones, igualdades, `has`, `nonempty`) y las anclas a código (que solo usan las citas de
  átomos).

## Lo que deskops necesita de la plataforma, desde su rol (2026-12-16)

La tabla de arriba sale de lo que el código de deskops usa hoy, así que solo cubre lo que ya existe. Si se
parte del rol (deskops es la capa de orquestación y workflow; el conocimiento, átomos y specs, pasa a specIR),
la plataforma debe dar trece capacidades. Las siete primeras deskops ya las usa; de la 8 a la 13 es donde falta
algo de sldb o donde deskops no usa lo que sldb ya tiene.

| # | Capacidad | Para qué la necesita el workflow | Estado en sldb |
|---|---|---|---|
| 1 | Documentos tipados | tareas, revisiones, corridas, notas como Markdown validado por modelo | existe, en uso |
| 2 | Store con índice y consultas | encontrar documentos por tipo y filtrarlos | existe, en uso |
| 3 | Transacciones | varias escrituras que entran juntas o no entran | existe, en uso |
| 4 | Máquina de estados con reglas | ciclo de vida como estados y transiciones, compuertas como reglas | existe, en uso (`take_transition`) |
| 5 | Huella del contrato | una revisión vence sola si la tarea cambia | existe, en uso (`document_contract_hash`) |
| 6 | Vistas | board, inbox y tarea como consultas que leen igual CLI, MCP y UI | existe, en uso (`run_view`) |
| 7 | Federación | mensajes entre repos y registro de repos | existe, en uso |
| 8 | Procedencia y actor en cada escritura y transición | saber si escribió o decidió una persona o un agente, y cuál | existe a medias: `sldb.by/at/via/authority` (`provenance.md`); deskops no lo llena |
| 9 | Reglas sobre el actor y su rol | "solo el dueño acepta una decisión", "el tester no es quien ejecutó" | sin verificar en el lenguaje de reglas |
| 10 | Eventos de escritura | que la UI y el coordinador se enteren cuando un agente cambia algo | decidido el 14-12 (`write-event-stream.md`), sin construir |
| 11 | Concurrencia por versión y edición por campos | editar en la UI sin pisar a otro | existe en parte (versión por fila); el contrato de editor `sldb/surface` está aceptado y sin ejecutar |
| 12 | Anclaje de comentarios que sobrevive a ediciones | comentarios en la tarea que no quedan colgando | el anclaje existe (`anchoring.md`); el reanclado no |
| 13 | Evidencia y veredictos como documentos, con lo que se vio | preflight y cierre auditables: qué leyó el revisor, qué comando corrió | diseño sin decidir (`evidence-model-family.md`) |

Los tags y namespaces y el grafo de referencias entre átomos dejan de ser requisitos de deskops y pasan a
specIR (`desk/drawer/plans/conocimiento-a-specir/`). El **anclaje al código no**: además de documentar, detecta
mutaciones, y eso es workflow (capacidad 14, ver [principios.md](principios.md) §7).

| 14 | Anclaje que detecta mutaciones | saber que cambió el código, el texto o el contrato al que apunta una tarea, un pill, un recibo o un test, y disparar el hook correspondiente | el anclaje y su estado (`intact`, `changed`, `lost`) existen (`anchoring.md`, `code-anchoring.md`); falta que el cambio de estado sea un evento |
