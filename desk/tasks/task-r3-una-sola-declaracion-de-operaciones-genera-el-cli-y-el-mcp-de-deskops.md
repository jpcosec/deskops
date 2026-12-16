---
sldb:
  by: agent
  at: '2026-12-16T01:24:58Z'
  authority: generated
  via: save_document_payload
id: task-r3-una-sola-declaracion-de-operaciones-genera-el-cli-y-el-mcp-de-deskops
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references:
- sldb/docs/architecture/plugins.md
- task-las-operaciones-de-deskops-son-una-interfaz-de-dominio-y-su-mcp-y-su-cli-salen-de-ella-sin-registros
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

deskops2 aplica sldb/docs/architecture/plugins.md §6 (JP 2026-12-15): sus operaciones son funciones de dominio con tipos y docstring en deskops2/operations/interface.py (con __all__), y una base MCP con FastMCP y una base CLI con cyclopts las recorren; ayuda desde el docstring; sldb plugins lint sobre la interfaz en verde. Todo en 800 líneas o menos, sin contar las funciones de dominio (R4, R5).

## Scope

_State what is in scope and what is out of scope._

Dentro: el mecanismo de declaración, la generación del CLI y del MCP, el formato de errores con la línea del arreglo, la skill generada. Fuera: las operaciones mismas (R4, R5).

## Implementation Path

_Outline the expected implementation route or affected surface._

Seguir el patrón del spike t266 (base MCP ~27 líneas, base CLI ~20, un bucle sobre interface.__all__). Resolver los dos detalles abiertos de §6: un render de salida para el CLI (no el repr de pydantic) y nombres iguales en ambas superficies (los del CLI de hoy: message send, review dispose…). Los comandos de instalación (init, bootstrap) quedan fuera de la interfaz. Reemplaza en deskops2 lo que pide task-las-operaciones-de-deskops-son-una-interfaz-de-dominio-y-su-mcp-y-su-cli-salen-de-ella-sin-registros para el paquete viejo.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops2/test_declaracion.py

## Done When

_Name the observable condition that makes the task complete._

Una operación de ejemplo aparece igual en deskops2 --help y en la lista de herramientas del MCP sin escribirla dos veces; el mecanismo mide 800 líneas o menos.
