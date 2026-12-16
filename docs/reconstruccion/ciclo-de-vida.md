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
| `legacy-resolved` | cualquier nodo → fin | manual: la tarea ya tenía un estado final antiguo | terminal |

**Reglas de recorrido:**

- Una tarea **nace en `ritual-execution` con `status: draft`**. Su primer avance es la **activación**.
- *Avanzar* considera solo las aristas **no manuales** que salen del nodo actual: toma la que se cumple, aplica
  sus efectos (validados contra el tipo de la tarea), agrega la transición al `history` y deja `current_node` en
  el nodo nuevo. De cada rito sale una sola arista no manual, así que el orden no importa.
- *Volver atrás* toma la única arista manual de vuelta (de pruebas a ejecución) y exige un motivo. Las otras
  aristas manuales (supersede, resolved-by, legacy-resolved) solo las toman los comandos de cierre.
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
  refactor piden `tests`, `commit` y `atom|materialization`; docs y decision piden `commit` y `document`;
  external pide `external`; aggregate pide `commit`. Refactor pide además un recibo `goldens`, que no es una
  evidencia sino un recibo de revisión. Una tarea sin tipo se trata como code y genera una alerta.
- **Lo que la tarea agrega solo avisa.** Los tipos que la tarea suma en `closeout_evidence` (al crearla, con
  `--evidence`) se verifican y se informan, pero no bloquean. Nunca quitan nada de lo que pide el tipo.
- **Dos chequeos:** *verificar* comprueba todo lo anterior y escribe un recibo `evidence` por cada tipo
  encontrado. Después, la **regla de cierre del tipo** exige sus recibos, aceptados e intactos, cuando se
  intenta la transición final.

| Evidencia | Se cumple si |
|---|---|
| `tests` | Las referencias o archivos de la tarea nombran un archivo de test que existe (por patrón: `tests/**/*.py`, `*.test.ts`, pruebas de node o los patrones que configure el repo). |
| `commit` | Las referencias nombran un commit que existe y es ancestro de HEAD. |
| `atom` / `materialization` | La tarea referencia un átomo, o uno de sus archivos cambiados está vinculado a un átomo o a un contrato de materialización. Una sola cubre ambas. Si el desk no tiene átomos, esta compuerta no aplica y el reporte lo dice. |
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
| **retire** | La tarea ya estaba resuelta antes de que existiera el ciclo de vida | Un motivo | La tarea se borra en un commit |
| **defer** | Se pospone | Un motivo | La tarea vuelve al cajón, en un commit |

El commit de cierre incluye **solo lo que escribió el cierre** (la tarea, los recibos, el run), nunca otros
cambios sin commitear del repo.

## Consistencia

Una tarea siempre está en uno de estos estados, y una escritura que la saque de ellos se rechaza:

| Estado | `current_node` | `history` | `status` |
|---|---|---|---|
| Nueva | `ritual-execution` (el nodo de entrada) | vacío | `draft` |
| En curso | el destino de la última transición | termina en esa transición | lo que esa transición fija (`active`, `ready_for_closeout`) |
| Cerrada por cierre | — | termina en `superseded`, `resolved-by` o `task_completes` | `superseded`, `resolved` o `closed` |
| Fuera del ciclo | vacío | vacío | `deferred` (diferida al cajón), o una tarea anterior al ciclo de vida: `draft` o un estado final antiguo (`resolved`, `closed`, `done`, `complete`) |

`task_type` tiene que coincidir con el tipo del documento. Los tipos registrados son los siete de la tabla. La
tarea genérica acepta un tipo vacío o un texto libre antiguo (`design`, `implementation`…): eso existe solo
para leer tareas viejas, y crear una tarea nueva exige un tipo registrado o evidencia declarada.

**Vocabulario de `status` de una tarea:** `draft`, `active`, `ready_for_closeout`, `closed`, `superseded`,
`resolved`, `deferred`, más los estados finales antiguos. Solo los cambian avanzar y cerrar. En los demás tipos
de documento, `status` es libre, salvo donde el tipo lo enumera: ADR (`accepted`, `superseded`), nota del inbox
(`open`, `closed`), recibo (`verdict`) y run (`outcome`).

## Fases y board

- Las tareas forman un **grafo de dependencias**. Una **fase** es una capa horizontal: tareas listas a la vez,
  con las dependencias cumplidas, que no se pisan y que pueden correr en paralelo.
- La fase siguiente no empieza hasta que la actual cierra. Cerrar una fase significa: todas sus tareas cerradas,
  cada una con su commit, la validación de integración compartida pasa, las pills que tocó la fase se
  reconcilian (vigente, redundante, graduada) y lo que se descubrió queda capturado como trabajo nuevo. Todo eso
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
