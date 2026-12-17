# Qué código se reutiliza y qué se borra (2026-12-16)

Regla de JP: lo que no se reutiliza se borra. No hay legacy.

## El paquete viejo `deskops/` (~37.000 líneas): se borra entero
Se borra en el corte (R8), cuando deskops2 pase a llamarse `deskops`. Antes: graph_ui deja de importarlo y los
stores consumidores reciben su `MIGRATE.md`. Sus tests de unidad se van con él; queda la suite de aceptación
(R1), que prueba el comportamiento por el CLI.

## deskops2 (8.427 líneas)

### Se reutiliza (workflow)
| Pieza | Líneas | Cambio |
|---|---|---|
| `operations/interface.py`, `surfaces/cli.py`, `surfaces/mcp.py`, `surfaces/http.py`, `operations/ui.py` | 722 | sin cambio: las superficies se generan de una sola declaración |
| `documents.py`, `desk.py` | 279 | sin cambio |
| `operations/flow.py` (crear, avanzar, editar, pills) | 530 | pills como documento de ejecución que se borra al graduar |
| `operations/closeout.py` | 616 | se borra el modo `retire`/`legacy-resolved` |
| `operations/review.py` | 518 | sin cambio |
| `operations/despacho.py` (contrato con el runtime) | 536 | estados vivos de la corrida; la corrida se borra al cerrar |
| `operations/mensajes.py`, `operations/cajon.py`, `operations/registro.py`, `operations/comentarios.py` | 1.062 | el cajón borra lo que se vuelve tarea |
| `operations/vistas.py`, `operations/_vistas_forma.py`, `operations/flujo.py` | 776 | R6 baja el Python de las vistas |
| `operations/mantenimiento.py` | 195 | sin migración de estados legacy |
| `operations/_comun.py` | ~290 | se quedan los ayudantes de store, archivos y retiro |
| Modelos de workflow: `task`, `task_types`, `task_lifecycle`, `board`, `ritual`, `review`, `run`, `role`, `runtime_profile`, `inbox`, `comment`, `pill`, `registry`, `repository`, `base`, `pointers`, `_tags`, `_template` | ~1.300 | se reclasifican en declaración, ejecución o generado; los tipos pasan a declararse como datos |

### Se va a specIR o se borra
| Pieza | Líneas | Destino |
|---|---|---|
| `operations/atomos.py` | 899 | specIR |
| la parte de grafo de `_comun.py` (`_graph`, referencias) | ~110 | specIR |
| `models/atom.py`, `adr.py`, `crossroad.py`, `protoatom.py`, `materialization.py` | 410 | specIR |
| `models/step.py` (`StepDoc`, 0 documentos en cinco desks), `models/faq.py` (`FAQDoc`, 0 documentos) | 50 | se borran |
| `data/faq.md` (copia idéntica de `docs/faq.md`) | — | se borra |
| `data/lifecycle/*-legacy-resolved.md` (5) y las constantes `LEGACY_RESOLVED_STATUSES` | — | se borran |
| `BoardDoc.tasks` (campo "legado"), campos `acknowledged_*` y `ack_reason` de la nota del inbox | — | se borran |
| plantillas de `data/model_templates/` de los modelos que se van | — | specIR o se borran |

Total: queda cerca de 6.900 líneas en deskops; ~1.470 van a specIR o se borran.

## En `desk/`
- Se borran: los 207 recibos de tareas ya cerradas, los nueve directorios vacíos de diseños retirados, los 98
  átomos que describen código.
- Van a specIR: los átomos de intención y decisión, los 399 contratos de materialización, `supersessions/`.

## Lo nuevo que deskops necesita de sldb
De las 14 capacidades de [plataforma.md](plataforma.md), estas no existen o no alcanzan:

| # | Pedido a sldb | Estado verificado |
|---|---|---|
| 1 | **Stream de eventos de escritura** (crear, cambiar, borrar, cambio de estado de un ancla) | decidido el 14-12 (`write-event-stream.md`), sin construir |
| 2 | **Hooks declarados por modelo** para crear, cambiar de estado y borrar, no solo en transiciones | hoy solo `attributes.hooks` de una transición, ejecutados por deskops |
| 3 | **Predicados sobre el actor** en el lenguaje de reglas ("solo el dueño acepta", "el tester no es el ejecutor") | `take_transition` ya recibe `actor`; el lenguaje de reglas no tiene predicado de actor |
| 4 | **Reanclado**: un ancla que se reubica cuando el texto se edita, y su cambio de estado como evento | el anclaje y `anchor_state` existen; el reanclado no |
| 5 | **Borrado declarado** como operación genérica: borrar un documento con razón y referencias, rastreable en git | deskops lo hace con `desk/retirements.jsonl`; sldb no lo ofrece |
| 6 | **Evidencia como documento**: qué se vio y qué comando corrió | diseño sin decidir (`evidence-model-family.md`) |

Lo que ya existe y deskops debe empezar a usar: la procedencia en cada escritura (`sldb.by/at/via/authority`),
el `actor` de `take_transition`, `create_model` y `__inherits__` para declarar tipos como datos, `__authority__`
para la clase de documento.
