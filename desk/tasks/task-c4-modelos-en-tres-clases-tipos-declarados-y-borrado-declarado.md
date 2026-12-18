---
sldb:
  by: agent
  at: '2026-12-18T02:20:28Z'
  authority: generated
  via: save_document_payload
id: task-c4-modelos-en-tres-clases-tipos-declarados-y-borrado-declarado
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-c3-el-spec-de-deskops-escrito-como-datos-con-los-modelos-de-specir
- task-r8-corte-a-deskops2-aceptacion-en-verde-renombre-migrate-md-y-borrar-el-paquete-viejo
pills: []
files:
- deskops/models
- deskops/operations/mantenimiento.py
- deskops/operations/closeout.py
- desk/spec
pointers: []
task_type: task.refactor
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/cambio-del-repo/README.md
---

# C4: modelos en tres clases, tipos declarados y borrado declarado

## Rationale

_Explain why this task exists or the business driver behind it._

Regla de JP (2026-12-16): un desk tiene documentos de declaración, de ejecución y generados; un documento de ejecución termina borrado y ese borrado queda en git; los tipos de tarea se extienden declarándolos, no escribiendo Python. Hueco visto el 17-12: closeout borra la tarea pero deja sus recibos (preflight, bundle, evidence-*) en desk/reviews/<tarea>/, huérfanos con alertas anchors/doc_lost; hoy se borran a mano.

## Goal

_Describe the concrete result this task must produce._

Dos cambios en el paquete deskops (este repo; antes deskops2, ya cortado en R8): (1) cada modelo de workflow lleva en __semantics__['type'] su clase: declaration, execution o generated (tag type:<clase>); (2) existe la operación `deskops desk prune`, que borra los documentos de ejecución terminados en un solo commit cuyo cuerpo nombra cada archivo borrado y por qué terminó. Los tipos de tarea declarados (sin clases Python) salen de esta tarea: quedan en C4b, que espera una respuesta de sldb.

## Scope

_State what is in scope and what is out of scope._

Clases (de los DomainEntityDoc de desk/spec): declaration = RitualDoc, RoleDoc, RepositoryDoc, RuntimeProfileDoc, StepDoc; execution = TaskDoc y sus siete subtipos, ReviewDoc, RunDoc, InboxNoteDoc, PillDoc, CommentDoc; generated = BoardDoc. Los modelos de conocimiento (AtomDoc, ADRDoc, MaterializationDoc, DeskFAQDoc, CrossroadDoc, ProtoAtomDoc) no llevan clase aquí: se van a specIR en C5. Qué es terminado para prune: un ReviewDoc o un RunDoc cuya tarea ya no existe en el store (su tarea cerró); un CommentDoc con status resolved. Prune no borra PillDoc: lista los pills que ninguna tarea abierta usa, porque antes de borrarlos lo durable debe pasar a código o a un átomo (decisión de una persona). InboxNoteDoc y TaskDoc ya se borran en ack y en closeout; prune no los toca. Fuera: tipos declarados (C4b), conocimiento (C5), hooks (C7).

## Implementation Path

_Outline the expected implementation route or affected surface._

(a) agregar la clase a __semantics__['type'] de cada modelo de la tabla; (b) operación desk prune en deskops/operations/mantenimiento.py, con --dry-run que solo lista, borrando con sldb docs untrack + git rm y un commit con un renglón '<ruta>: <razón>' por archivo; (c) tests de aceptación.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests
- ruff check deskops tests

## Done When

_Name the observable condition that makes the task complete._

["sldb models show <Modelo> --store .sldb muestra type:<clase> para cada modelo de la tabla del Scope", "Un test de aceptación crea una tarea, le corre preflight, la cierra, corre deskops desk prune y encuentra en git log un commit que borra desk/reviews/<tarea>/preflight-1.md con la razón 'su tarea cerró'", "desk prune --dry-run no borra nada y lista lo mismo que borraría", "python -m pytest -q -n 2 tests en verde"]
