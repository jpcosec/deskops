---
sldb:
  by: agent
  at: '2026-12-17T18:41:51Z'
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
files: []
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

Tres cambios en el paquete deskops (el que era deskops2 antes del corte R8): cada modelo lleva el tag semántico type.declaration, type.execution o type.generated; los siete tipos de tarea son modelos declarados con sldb create_model que heredan de TaskDoc (__inherits__) en vez de clases Python; y existe `deskops desk prune`, que borra los documentos de ejecución terminados en un commit que nombra cada uno y por qué terminó.

## Scope

_State what is in scope and what is out of scope._

Dentro: deskops/models y deskops/data del paquete cortado, la operación prune y sus tests de aceptación. La clase de cada modelo y cuándo termina un documento de ejecución salen de los DomainEntityDoc de desk/spec/ (tarea C3). Los siete tipos: task.code, task.docs, task.debug, task.refactor, task.decision, task.external, task.aggregate. Fuera: modelos de conocimiento (átomos, ADR, materializaciones: tarea C5), hooks (C7).

## Implementation Path

_Outline the expected implementation route or affected surface._

["Tag type.* en cada modelo según su DomainEntityDoc", "Reemplazar las clases TaskCodeDoc… TaskAggregateDoc por modelos declarados con create_model y __inherits__ TaskDoc", "Implementar deskops desk prune: busca documentos de ejecución terminados, los borra y commitea con la razón", "Tests de aceptación para las tres cosas"]

## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests/aceptacion
- sldb models list --store .sldb

## Done When

_Name the observable condition that makes the task complete._

En deskops/models solo TaskDoc es una clase Python de tarea; sldb models list muestra los siete tipos declarados; cada modelo tiene su tag type.*; y un test de aceptación crea una tarea, la cierra, corre deskops desk prune y encuentra en git un commit que borra sus recibos con la razón.
