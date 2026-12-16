---
sldb:
  by: agent
  at: '2026-12-16T00:51:44Z'
  authority: generated
  via: create_document
id: task-r2-nucleo-nuevo-de-deskops-tipos-reglas-ciclo-de-vida-y-ritos-como-datos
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
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/reescritura-deskops/README.md
---

# R2 Núcleo nuevo de deskops: tipos, reglas, ciclo de vida y ritos como datos

## Rationale

_Explain why this task exists or the business driver behind it._

Lo que vale de deskops ya es dato; el núcleo nuevo lo copia y lo registra en sldb sin código alrededor.

## Goal

_Describe the concrete result this task must produce._

El paquete deskops2/ registra los 24 tipos de documento, las 19 reglas, el grafo del ciclo de vida, los ritos y las plantillas como plugin de sldb, con un acceso a documentos mínimo sobre sldb.api; en 2.000 líneas de Python o menos.

## Scope

_State what is in scope and what is out of scope._

Dentro: modelos con sus validadores (consistencia del ciclo de vida, task_type), registro del plugin, semillas del desk (declaración inicial), lectura y escritura de documentos por selector. Fuera: comandos, vistas, despacho, migraciones.

## Implementation Path

_Outline the expected implementation route or affected surface._

Copiar los contratos de deskops/core/models y las semillas de deskops/data; reescribir lo demás contra docs/reconstruccion/modelo.md y formato.md; solo sldb.api.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops2/test_nucleo.py
- find deskops2 -name '*.py' | xargs cat | wc -l

## Done When

_Name the observable condition that makes the task complete._

deskops2 se registra en un store de prueba, sldb stores check pasa con los 24 tipos y las semillas, y find deskops2 -name '*.py' | xargs cat | wc -l da 2.000 o menos.
