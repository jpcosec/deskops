---
sldb:
  by: agent
  at: '2026-12-15T01:37:05Z'
  authority: generated
  via: create_document
id: task-deskops-sin-legacy-fuera-los-shims-de-la-raiz-graph-ui-migrado-y-la-suite-vieja-retirada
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
task_type: task.refactor
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# deskops sin legacy: fuera los shims de la raíz, graph_ui migrado y la suite vieja retirada

## Rationale

_Explain why this task exists or the business driver behind it._

JP 2026-12-14: no se avanza a UI/MCP hasta cerrar legacy, paquete sobre sldb y calidad. Medido: 8 shims de compat en la raíz del paquete, 16 archivos en tests/RETIRO.md, 222 menciones legacy/compat, carpetas vacías.

## Goal

_Describe the concrete result this task must produce._

La raíz de deskops/ no tiene shims de compatibilidad, UIs/graph_ui importa las rutas nuevas, tests/RETIRO.md queda sin filas y el código no tiene ramas legacy muertas.

## Scope

_State what is in scope and what is out of scope._

Entra: los shims deskops/{doc_access,bootstrap,paths,lifecycle,mcp_extension}.py y deskops/{cli,models,services}/; migrar sus consumidores en UIs/graph_ui (frontends/mindmap/deskops_routes.py, frontends/desk/serve.py y tests); borrar carpetas sin .py; retirar las filas de tests/RETIRO.md (soporte→mover helpers, candidato→borrar tras verificar aceptación, mantener→mudar a su capa); borrar ramas legacy/compat muertas. Sale: migraciones de desks viejos en ops/migrations (son función viva), el paso a sldb.api (otra tarea), MCP y UI.

## Implementation Path

_Outline the expected implementation route or affected surface._

Primero graph_ui (commit en su repo, con sus tests en verde), después borrar shims; luego RETIRO.md fila por fila; por último grep de legacy/compat/deprecat y borrar lo muerto.

## Validation

_List the checks required before this task can close._

- python -m pytest tests/arquitectura -q
- cd ../UIs/graph_ui && python -m pytest -q

## Done When

_Name the observable condition that makes the task complete._

No hay shims en la raíz; graph_ui pasa sus tests con las rutas nuevas; tests/arquitectura/test_suite_retirement.py pasa con el inventario vacío; suite completa en verde.
