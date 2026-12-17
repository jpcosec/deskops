# Ciclo de vida de una tarea

El ciclo de vida es un **grafo declarado como datos**. Los nodos son ritos y las aristas son transiciones, cada
una con una condición y unos efectos. Las reglas por tipo de tarea se agregan como compuertas. Cambiar el flujo
es editar ese grafo y esas reglas, no programar.

## Nodos y transiciones

```mermaid
flowchart LR
  new([tarea nueva<br/>status = draft]) --> E[ritual-execution]
  E -->|task_hands_to_testing<br/>compuerta de activación del tipo<br/>status = active| T[ritual-testing]
  T -.->|task_returns_to_execution<br/>manual, con motivo<br/>status = active| E
  T -->|task_hands_to_closeout<br/>si validation no está vacía<br/>status = ready_for_closeout| C[ritual-closeout]
  C -->|task_completes<br/>si status = ready_for_closeout<br/>compuerta de cierre del tipo<br/>status = closed, terminal| done([complete: la tarea sale de desk/tasks])
  E & T & C -.->|superseded, manual, terminal| sup([superseded])
  E & T & C -.->|resolved-by, manual, terminal| res([resolved])
```

| Transición | Desde → hacia | Condición | Efecto |
|---|---|---|---|
| `task_hands_to_testing` | ejecución → pruebas | la **regla de activación** del tipo | `status: active` |
| `task_returns_to_execution` | pruebas → ejecución | manual: solo pidiéndola (volver atrás), con un motivo que queda en el historial | `status: active` |
| `task_hands_to_closeout` | pruebas → cierre | la tarea tiene `validation` | `status: ready_for_closeout` |
| `task_completes` | cierre → fin | `status = ready_for_closeout` + compuerta de cierre del tipo | `status: closed`, terminal |
| `superseded` | cualquier nodo → fin | manual: un motivo y una referencia que exista | `status: superseded`, terminal |
| `resolved-by` | cualquier nodo → fin | manual: un commit ancestro y un test | `status: resolved`, terminal |

**Reglas de recorrido:**

- Una tarea **nace en `ritual-execution` con `status: draft`**. Su primer avance es la **activación**.
- *Avanzar* considera solo las aristas **no manuales** que salen del nodo actual: toma la que se cumple, aplica
  sus efectos (validados contra el tipo de la tarea), agrega la transición al `history` y deja `current_node` en
  el nodo nuevo. De cada rito sale una sola arista no manual, así que el orden no importa.
- *Volver atrás* toma la única arista manual de vuelta (de pruebas a ejecución) y exige un motivo. Las otras
  aristas manuales (supersede, resolved-by) solo las toman los comandos de cierre.
- Si la compuerta no se cumple, la tarea **no se mueve** y el sistema dice qué compuerta falló y qué falta.
- *Avanzar* nunca toma la transición terminal. La única forma de cerrar es el comando de **cierre**, que verifica
  la evidencia, hace el commit y saca la tarea de `desk/tasks/`.
- *¿Qué sigue?* no cambia nada: lee el rito del nodo actual (`next_actions`, `advance_when`) y lo muestra. Si
  se pide, dibuja el grafo.
- El grafo y las reglas son **semillas del sistema**: se instalan en cada desk al inicializarlo y una
  actualización del desk restaura la versión del sistema. Una segunda actualización no cambia nada.

## Activación

Una tarea sale de ejecución hacia pruebas (y pasa de `draft` a `active`) solo si se cumple la **regla de
activación de su tipo**. La regla se evalúa en ese momento (`on_transition`) sobre las tareas que están en
`ritual-execution` (ver la tabla de tipos en
[modelo.md](modelo.md#tarea-taskdoc)). Los recibos que piden esas reglas deben estar **aceptados e intactos**.
Algunas reglas exigen además que el recibo venga de un motor y no de un humano: así se fuerza que la tarea se
pruebe con un lector sin contexto antes de despacharla.

## Cierre y evidencia

La evidencia se **declara al crear la tarea** y al cerrar se verifica **exactamente eso**. El reporte siempre
dice "esta tarea declaró X; encontré Y".

- **Lo que exige el tipo bloquea.** Cada tipo saca su evidencia de su propia regla de cierre: code, debug y
  refactor piden `tests`, `commit` y `atom|materialization` (esas dos se verifican contra specIR; ver [a-specir.md](a-specir.md)); docs y decision piden `commit` y `document`;
  external pide `external`; aggregate pide `commit`. Refactor pide además un recibo `goldens`, que no es una
  evidencia sino un recibo de revisión.
- **Lo que la tarea agrega solo avisa.** Los tipos que la tarea suma en `closeout_evidence` (al crearla, con
  `--evidence`) se verifican y se informan, pero no bloquean. Nunca quitan nada de lo que pide el tipo.
- **Dos chequeos:** *verificar* comprueba todo lo anterior y escribe un recibo `evidence` por cada tipo
  encontrado. Después, la **regla de cierre del tipo** exige sus recibos, aceptados e intactos, cuando se
  intenta la transición final.

| Evidencia | Se cumple si |
|---|---|
| `tests` | Las referencias o archivos de la tarea nombran un archivo de test que existe (por patrón: `tests/**/*.py`, `*.test.ts`, pruebas de node o los patrones que configure el repo). |
| `commit` | Las referencias nombran un commit que existe y es ancestro de HEAD. |
| `atom` / `materialization` | La tarea referencia un átomo, o uno de sus archivos cambiados está vinculado a un átomo o a un contrato de materialización. Una sola cubre ambas. Los átomos viven en specIR. Si el desk no los usa, esta compuerta no aplica y el reporte lo dice. |
| `document` | Las referencias o archivos nombran un documento que existe. |
| `external` | Las referencias tienen una URL http(s). |

Verificar escribe un **recibo `evidence`** por cada evidencia declarada. La regla de cierre del tipo consulta
esos recibos. Si cambiaron archivos `.py` y la tarea no declaró `tests`, el cierre no se bloquea pero avisa.

**Formas de cerrar:**

| Cierre | Cuándo | Qué pide | Qué deja |
|---|---|---|---|
| **commit** | El trabajo está hecho | La evidencia declarada; opcionalmente una carpeta de run | Un commit hecho por el sistema, con trailers que lo enlazan a la tarea y al run; la tarea sale del desk |
| **resolved-by** | El trabajo ya entró por otro camino (un PR) | Un commit ancestro y un test | Commit de cierre con `status: resolved` |
| **supersede** | Lo que la tarea pedía ya no existe | Un motivo y una referencia que exista (commit ancestro o ruta) | Commit de cierre con `status: superseded` |
| **defer** | Se pospone | Un motivo | La tarea vuelve al cajón, en un commit |

El commit de cierre incluye **solo lo que escribió el cierre** (la tarea, los recibos, el run), nunca otros
cambios sin commitear del repo.

## El último paso es el borrado

Una tarea no termina en un estado: termina **borrada**. Todo cierre (commit, resolved-by, supersede, defer)
deja la tarea fuera de `desk/tasks/` en un commit propio, y ese commit dice qué se borró, por qué y con qué
verbo. Lo mismo vale para los demás documentos de ejecución (recibos, runs, pills, notas del inbox, ítems del
cajón): su último paso es un borrado declarado y rastreable en git. No hay modo "legacy" ni estados antiguos que
leer: una migración lleva el store al modelo vigente y borra lo viejo.

## Hooks

Un **hook** es una acción que dispara un evento sobre un documento.
- **Hoy** solo existen en las **transiciones** del ciclo de vida de la tarea, como comandos declarados en la
  transición. Corren después de tomarla y solo cuando alguien llama a `deskops advance`.
- **Decidido, pendiente:** cada tipo de documento declara sus hooks **al crearse, al cambiar de estado y al
  borrarse**, y un tipo que extiende otro hereda los suyos y puede sumar los propios. Ejemplo: llega una nota al
  inbox, un hook levanta una alerta; según la nota, abre una tarea para un bug o lanza un test o un lint.
  Ejemplo de tipo: una tarea de UI trae por defecto los hooks de build y captura.
- El cambio de estado de un ancla (`intact` a `changed` o `lost`) también dispara los hooks del tipo.
- Requiere el stream de eventos de escritura de la plataforma (capacidad 10 de [plataforma.md](plataforma.md)) y
  la declaración de hooks por modelo (ver [codigo.md](codigo.md)).

## Consistencia

Una tarea siempre está en uno de estos estados, y una escritura que la saque de ellos se rechaza:

| Estado | `current_node` | `history` | `status` |
|---|---|---|---|
| Nueva | `ritual-execution` (el nodo de entrada) | vacío | `draft` |
| En curso | el destino de la última transición | termina en esa transición | lo que esa transición fija (`active`, `ready_for_closeout`) |
| Cerrada por cierre | — | termina en `superseded`, `resolved-by` o `task_completes` | `superseded`, `resolved` o `closed` |
| Fuera del ciclo | vacío | vacío | `deferred` (diferida al cajón) |

`task_type` tiene que coincidir con el tipo del documento. Los tipos registrados son los siete de la tabla, y
crear una tarea exige un tipo registrado o evidencia declarada.

**Vocabulario de `status` de una tarea:** `draft`, `active`, `ready_for_closeout`, `closed`, `superseded`,
`resolved`, `deferred`. Solo los cambian avanzar y cerrar. En los demás tipos
de documento, `status` es libre, salvo donde el tipo lo enumera: nota del inbox
(`open`), recibo (`verdict`) y run (`outcome`).

## Fases y board

- Las tareas forman un **grafo de dependencias**. Una **fase** es una capa horizontal: tareas listas a la vez,
  con las dependencias cumplidas, que no se pisan y que pueden correr en paralelo.
- La fase siguiente no empieza hasta que la actual cierra. Cerrar una fase significa: todas sus tareas cerradas,
  cada una con su commit, la validación de integración compartida pasa, las pills que tocó la fase se
  reconcilian (vigente, redundante o graduada: lo estable fluye al código o a specIR y la pill se borra) y lo que se descubrió queda capturado como trabajo nuevo. Todo eso
  va en un **commit de fase** aparte, que no esconde trabajo de tareas.
- **Integrar** una tarea cerrada (o una fase entera) corre sus compuertas y la suite completa en una copia
  limpia, y empuja a la rama de integración, directo o con un PR.

## Revisión en frío

Antes de planear, promover o ejecutar, un **revisor barato y aislado** lee solo lo que se le da (la tarea sola,
o la tarea con su contexto), sin historia, memoria ni herramientas, y reformula lo que entendió, sus
ambigüedades y un plan sin ejecutar. El coordinador compara eso con la intención: no basta con un "OK". Cada
revisión queda como recibo atado al hash exacto de lo que se leyó. Si la entrada cambia, el recibo deja de
valer, y una comprobación sin modelo dice qué recibos quedaron viejos. Un revisor barato que falla no se
reemplaza por uno experto para conseguir la aprobación.

## Decisiones abiertas (2026-12-16)

Propuestas conversadas con JP, sin decidir ni implementar.

### Quién comprueba que algo está cumplido y quién mueve los estados
- **Hoy:** nada se mueve solo. Una persona o un agente llama a `deskops advance`; sldb evalúa la condición de la transición y la regla del tipo; `closeout verify` calcula la evidencia; el preflight lo emite un agente como recibo. Sin esa llamada la tarea se queda quieta, y por eso el 70% de los cierres son a posteriori (`resolved-by`).
- **Hooks:** ya existen como comandos declarados en la transición, que corren después de tomarla (el desk real tiene uno que avisa al coordinador y encola al tester). Sirven para reaccionar, no para decidir.
- **Propuesta:** que el sistema se mueva solo con el stream de eventos de escritura de sldb (capacidad 10 de [plataforma.md](plataforma.md)) más un oyente que vuelva a evaluar las compuertas cuando cambia algo de lo que dependen.
- **Juicios no deterministas con Jev:** "¿el diff cumple el `done_when`?", "¿la tarea es ambigua?", "¿el documento sigue diciendo lo que dice su átomo?". Un juicio tipado con probabilidad, más barato que un agente completo: con confianza alta alimenta la compuerta, con confianza baja pasa a una persona. Respeta el átomo `atom-automatic-routines-vs-llm-tasks` (lo determinista a tests y compuertas, el juicio a un modelo). Falta leer la documentación de Jev.

### Especializar flujos y crear nuevos
- **Hoy es un monolito:** un solo grafo de ciclo de vida para todo el desk; sus documentos son semillas administradas que `desk update --apply` reescribe (un repo que cambia su flujo lo pierde); los tipos de tarea son clases de Python; solo las reglas de activación y cierre son datos.
- **Propuesta:** un flujo es un conjunto de documentos (estados, transiciones, reglas, hooks) declarado con los modelos de specIR (`StateDoc`, `PolicyDoc`), con herencia entre flujos. Especializar es declarar un flujo que extiende otro y cambia solo lo suyo (como `task.refactor` sobre `task.code`). Crear uno nuevo es escribir documentos, sin Python. Las semillas dan el flujo base y nunca pisan lo que el repo declaró.
- Sigue la regla del workspace: un estándar es una notación, no código; un flujo también es contenido.

### Quién revisa y corrige los documentos
- **Hoy:** las tareas se revisan (preflight antes de activarse); los documentos y los átomos no los revisa nadie de forma sistemática. `deskops drift check` existe y no dispara nada; el 82% de los contratos de materialización de deskops y sldb apunta a archivos que no existen; los átomos se reescribieron para calzar con el código sin revisión.
- **Propuesta:** con el conocimiento en specIR, specIR detecta la deriva (documento contra átomo, átomo contra código) y manda una nota al inbox de deskops, que se vuelve una tarea `task.docs` con su flujo. Corrige quien toma la tarea; Jev puede hacer el primer filtro.
