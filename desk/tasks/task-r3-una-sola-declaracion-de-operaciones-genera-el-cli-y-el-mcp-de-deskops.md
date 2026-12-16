---
sldb:
  by: agent
  at: '2026-12-16T00:51:46Z'
  authority: generated
  via: create_document
id: task-r3-una-sola-declaracion-de-operaciones-genera-el-cli-y-el-mcp-de-deskops
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-r2-nucleo-nuevo-de-deskops-tipos-reglas-ciclo-de-vida-y-ritos-como-datos
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/reescritura-deskops/README.md
---

# R3 Una sola declaración de operaciones genera el CLI y el MCP de deskops

## Rationale

_Explain why this task exists or the business driver behind it._

Hoy los 136 comandos están escritos tres veces (CLI, MCP, fachada) en 11.000 líneas.

## Goal

_Describe the concrete result this task must produce._

Cada operación de deskops2 se declara una vez (nombre, parámetros tipados, si escribe, si es de uso diario) y de esa declaración salen el CLI y el servidor MCP con fastmcp; en 800 líneas o menos.

## Scope

_State what is in scope and what is out of scope._

Dentro: el mecanismo de declaración, la generación del CLI y del MCP, el formato de errores con la línea del arreglo, la skill generada. Fuera: las operaciones mismas (R4, R5).

## Implementation Path

_Outline the expected implementation route or affected surface._

Seguir la taxonomía decidida el 2026-11-25 (sldb/desk/drawer/plans/pedidos-de-specir-y-graph-ui/); si sldb ya ofrece la declaración de comandos, usarla y no escribirla.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops2/test_declaracion.py

## Done When

_Name the observable condition that makes the task complete._

Una operación de ejemplo aparece igual en deskops2 --help y en la lista de herramientas del MCP sin escribirla dos veces; el mecanismo mide 800 líneas o menos.
