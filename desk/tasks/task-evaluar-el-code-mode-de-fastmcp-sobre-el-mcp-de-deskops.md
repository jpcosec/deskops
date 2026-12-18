---
sldb:
  by: agent
  at: '2026-12-18T10:22:15Z'
  authority: generated
  via: save_document_payload
id: task-evaluar-el-code-mode-de-fastmcp-sobre-el-mcp-de-deskops
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 1b8276e8b
- desk/atoms/atom-el-code-mode-de-fastmcp-encadena-operaciones-de-deskops-en-una-llamada-y-ahorra-contexto.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.docs
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-evaluar-el-code-mode-de-fastmcp-para-que-los-agentes-encadenen-operaciones-de-deskops-en-codigo.md@ed6eba1b8d029aeb4e25d9a94386be12535e51c8
---

# Evaluar el code mode de FastMCP sobre el MCP de deskops

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Hay un átomo con la evaluación medida del code mode de FastMCP (fastmcp.experimental.transforms.code_mode.CodeMode) sobre el servidor de deskops.surfaces.mcp: cuánto contexto ahorra, si encadena operaciones en una llamada, cómo se ven los errores, cómo busca y qué riesgos trae; con una recomendación.

## Scope

_State what is in scope and what is out of scope._

Entra: una prueba en /tmp con el cliente de fastmcp en memoria sobre el desk real, solo lecturas, y el átomo. No entra: adoptarlo en deskops.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) script en /tmp/codemode que arma build_mcp() con y sin CodeMode, mide el tamaño de los esquemas, encadena list_tasks + show_task + reconcile en un execute y prueba search y un error. 2) átomo con las cifras.

## Validation

_List the checks required before this task can close._

- test -f desk/atoms/atom-el-code-mode-de-fastmcp-encadena-operaciones-de-deskops-en-una-llamada-y-ahorra-contexto.md

## Done When

_Name the observable condition that makes the task complete._

Existe el átomo con las cifras medidas y la recomendación.
