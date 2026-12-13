---
sldb:
  by: agent
  at: '2026-12-13T05:26:31Z'
  authority: generated
  via: create_document
id: task-capas-md-se-pone-al-dia-con-el-codigo-de-hoy-antes-de-mover-modulos-en-e1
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
---

# capas.md se pone al dia con el codigo de hoy antes de mover modulos en E1

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Que desk/drawer/plans/deskops-plugin-de-sldb/capas.md asigne cada modulo actual de deskops/ a su paquete y diga como se resuelve cada import que hoy cruza capas, para que E1 pueda ejecutarse moviendo codigo.

## Scope

_State what is in scope and what is out of scope._

Entra: asignar los modulos nuevos desde bf4dd510; decidir donde va cada uso de subprocess hoy en modulos de core (lifecycle_hooks, atoms, closeout_gates); resolver los imports de core hacia capas superiores (tag_vocabulary, identity, runtime.Task, operations, bootstrap, graph, model_introspection); decir como se parte ClosureService ahora que es una sola clase de 2748 lineas; quitar el split de dispatch ya resuelto por prompt_view. Medido con import-linter/grimp sobre main, no a ojo. No entra: mover codigo.

## Implementation Path

_Outline the expected implementation route or affected surface._

desk/drawer/plans/deskops-plugin-de-sldb/capas.md

## Validation

_List the checks required before this task can close._

- Listado de modulos de deskops/ contra la tabla: ninguno sin asignar
- Grafo de imports medido (grimp o import-linter) adjunto como resumen

## Done When

_Name the observable condition that makes the task complete._

Cada modulo de deskops/ en main aparece en la tabla con su paquete, y cada import que cruza capas tiene su resolucion (mover a otra capa, invertir dependencia o reexport), con la medicion que lo respalda.
