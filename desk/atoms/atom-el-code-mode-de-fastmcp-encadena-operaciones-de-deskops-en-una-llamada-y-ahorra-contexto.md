---
sldb:
  by: agent
  at: '2026-12-18T10:21:22Z'
  authority: generated
  via: create_document
id: atom-el-code-mode-de-fastmcp-encadena-operaciones-de-deskops-en-una-llamada-y-ahorra-contexto
title: El code mode de FastMCP encadena operaciones de deskops en una llamada y ahorra
  contexto
five_wh_one_plus: why
tags:
- system:deskops
- topic:workflow
pointers: []
---

# El code mode de FastMCP encadena operaciones de deskops en una llamada y ahorra contexto

## Answer

Medido el 2026-12-18 con fastmcp 4.2.9 sobre deskops.surfaces.mcp (CodeMode en fastmcp.experimental): los 59 tools pasan de 52.8 KB de esquema a 3 (search, get_schema, execute) y 2.5 KB; list_tasks + show_task + reconcile corren en un solo execute (1 llamada del modelo en vez de 3, 4.3 s igual); un error de argumentos vuelve legible con la lista de parámetros válidos. Límites: search es BM25 sobre los docstrings en inglés ('cerrar tarea' no encuentra nada), las listas vuelven envueltas en {'result': [...]}, la API es experimental, y execute puede llamar herramientas que escriben, así que el cliente pierde la aprobación por herramienta. Recomendación: ofrecerlo como modo opcional de solo lectura (CodeMode sobre las operaciones con writes=False), no como reemplazo.
