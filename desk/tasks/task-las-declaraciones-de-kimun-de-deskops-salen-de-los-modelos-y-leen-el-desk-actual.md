---
sldb:
  by: agent
  at: '2026-12-26T04:38:42Z'
  authority: generated
  via: create_document
id: task-las-declaraciones-de-kimun-de-deskops-salen-de-los-modelos-y-leen-el-desk-actual
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on: []
pills: []
files:
- kimun/packages/deskops/onto/src/deskops/onto.clj
- kimun/packages/deskops/onto/pkg.edn
- kimun/packages/deskops/readers/src/deskops/readers.clj
- kimun/packages/deskops/readers/pkg.edn
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Las declaraciones de kimun de deskops salen de los modelos y leen el desk actual

## Rationale

_Explain why this task exists or the business driver behind it._

El paquete onto quedo atrasado respecto de los modelos y readers no daba los campos que piden las formas

## Goal

_Describe the concrete result this task must produce._

deskops/onto regenerado con el compilador de sldb y deskops/readers declara los campos de las formas y las proyecciones de tareas, atomos y rituales

## Scope

_State what is in scope and what is out of scope._

kimun/packages/deskops/onto (generado) y kimun/packages/deskops/readers

## Implementation Path

_Outline the expected implementation route or affected surface._

Regenerar con scripts/compile_kimun_packages.py y sumar las lecturas y proyecciones a readers.clj

## Validation

_List the checks required before this task can close._

- kimun declare read, doctor, stores health y models check

## Done When

_Name the observable condition that makes the task complete._

kimun declare read lee el repo y doctor baja sus errores de forma
