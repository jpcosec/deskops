---
sldb:
  by: agent
  at: '2026-12-16T01:00:55Z'
  authority: generated
  via: create_document
id: task-las-operaciones-de-deskops-son-una-interfaz-de-dominio-y-su-mcp-y-su-cli-salen-de-ella-sin-registros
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
---

# Las operaciones de deskops son una interfaz de dominio y su MCP y su CLI salen de ella sin registros a mano

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

Según `sldb/docs/architecture/plugins.md` §6 (aprobada por JP 2026-12-15): las operaciones diarias de deskops (tareas, mensajes, revisión, cierre, cola, despacho) quedan como funciones de dominio con tipos y docstring en una interfaz (`deskops/operations/interface.py`, con `__all__`), y el MCP y el CLI de uso diario se arman recorriendo esa lista. Se retiran la tabla `MCP_SURFACE` (`deskops/surfaces/mcp_surface.py`), los 102 `def` escritos a mano de `deskops/surfaces/mcp_extension.py` y el test que los mantenía alineados.



## Scope

Dentro: la interfaz (delegando en `DeskopsOperations`, sin duplicar lógica), la base MCP (FastMCP, bucle sobre `__all__`, mismos niveles de escritura que hoy), la base CLI de uso diario con cyclopts (mismo bucle) y `sldb plugins lint` sobre la interfaz en verde. Fuera: los comandos de instalación y administración (`bootstrap`, `init`, `mcp install`, `skill build`, `queue run`, `integrate`): siguen en el CLI escrito a mano. El render de salida del CLI se mantiene (cyclopts imprime el repr de pydantic).



## Implementation Path

Patrón probado en el spike t266 (mini-plugin sintético: base MCP 27 líneas, base CLI 20, una función nueva aparece sola en CLI, MCP y HTTP). Los nombres del CLI conservan los de hoy (`message send`, `review dispose`…): la interfaz agrupa por sustantivo. Requiere `sldb plugins lint` (tarea de sldb t267) en main.



## Validation

_List the checks required before this task can close._

- un test agrega una función a la interfaz y la ve en `deskops --help` y en el `list_tools` del MCP sin tocar las bases
- `sldb plugins lint deskops.operations.interface` sale 0
- la suite de deskops pasa (los tests de superficie se adaptan, no se borran sin reemplazo)

## Done When

_Name the observable condition that makes the task complete._

`MCP_SURFACE` y las herramientas escritas a mano ya no existen en main; el MCP y el CLI diario salen de la interfaz.
