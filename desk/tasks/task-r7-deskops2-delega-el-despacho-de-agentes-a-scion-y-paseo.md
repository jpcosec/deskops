---
sldb:
  by: agent
  at: '2026-12-16T00:51:54Z'
  authority: generated
  via: create_document
id: task-r7-deskops2-delega-el-despacho-de-agentes-a-scion-y-paseo
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-r4-operaciones-del-flujo-en-deskops2-crear-editar-avanzar-revisar-y-cerrar
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/reescritura-deskops/README.md
---

# R7 deskops2 delega el despacho de agentes a scion y paseo

## Rationale

_Explain why this task exists or the business driver behind it._

4.900 líneas de orquestación (lanzar, supervisar, cosechar, integrar, cola) son trabajo de los runtimes, no del flujo de trabajo.

## Goal

_Describe the concrete result this task must produce._

deskops2 arma el prompt desde la vista de la tarea, escribe el RunDoc y lee el resultado; lanzar, supervisar, cosechar, integrar y la cola los hacen scion y paseo, pedidos en sus inbox; 500 líneas o menos.

## Scope

_State what is in scope and what is out of scope._

Dentro: el contrato deskops↔runtime (qué entrega deskops, qué devuelve el runtime), los pedidos a scion y paseo, roles y perfiles de runtime. Fuera: implementar el lado del runtime.

## Implementation Path

_Outline the expected implementation route or affected surface._

Escribir el contrato en docs/reconstruccion/integraciones.md, mandar los pedidos con deskops message send --to scion y a paseo, e implementar solo el lado de deskops.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops2/test_runtime_contrato.py

## Done When

_Name the observable condition that makes the task complete._

Un run lanzado por scion o paseo con el prompt de deskops2 termina con un RunDoc completo y el cierre lo enlaza; el código de R7 mide 500 líneas o menos.
