---
sldb:
  by: agent
  at: '2026-12-17T14:52:42Z'
  authority: generated
  via: create_document
id: task-c3-el-spec-de-deskops-escrito-como-datos-con-los-modelos-de-specir
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on: []
pills: []
files: []
pointers: []
task_type: task.docs
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/cambio-del-repo/README.md
---

# C3: el spec de deskops escrito como datos con los modelos de specIR

## Rationale

_Explain why this task exists or the business driver behind it._

El código fue la única fuente de verdad y se perdió el spec; deskops necesita un spec explícito que lo gobierne (docs/reconstruccion/principios.md).

## Goal

_Describe the concrete result this task must produce._

El ciclo de vida, los tipos de documento, sus reglas y sus hooks están declarados como documentos del store de deskops, con los modelos de specIR (StateDoc, PolicyDoc, DomainEntityDoc).

## Scope

_State what is in scope and what is out of scope._

Escribir desde docs/reconstruccion/ (modelo, ciclo-de-vida, principios) los documentos de declaración. Bloqueada hasta que specIR acepte el pedido (nota 8fb4a38b en su inbox). Sin código.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- sldb stores check --store .sldb

## Done When

_Name the observable condition that makes the task complete._

Cada clase y tipo de docs/reconstruccion/modelo.md tiene su documento de declaración en el store y sldb stores check no muestra errores nuevos.
