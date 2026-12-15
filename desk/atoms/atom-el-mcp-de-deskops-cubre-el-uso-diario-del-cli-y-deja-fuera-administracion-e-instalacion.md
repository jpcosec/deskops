---
sldb:
  by: agent
  at: '2026-12-15T21:34:39Z'
  authority: generated
  via: create_document
id: atom-el-mcp-de-deskops-cubre-el-uso-diario-del-cli-y-deja-fuera-administracion-e-instalacion
title: El MCP de deskops cubre el uso diario del CLI y deja fuera administración e
  instalación
five_wh_one_plus: what
tags:
- system:deskops
- topic:mcp
- topic:cli
pointers: []
---

# El MCP de deskops cubre el uso diario del CLI y deja fuera administración e instalación

## Answer

El servidor MCP de deskops es el de sldb con la extensión de deskops (deskops.surfaces.mcp_extension) y delega en deskops.operations, la misma fachada que usa el CLI escrito a mano. Qué comandos cubre vive como dato en deskops/surfaces/mcp_surface.py (MCP_SURFACE): uso diario (lecturas y escrituras sobre el desk, con herramientas deskops_*) dentro, y administración/instalación/proceso (bootstrap, init, mcp install, migraciones, materializadores, queue run, integrate, test targeted) fuera, cada uno con su motivo. Las escrituras exigen el nivel 1 del operador del servidor. tests/surfaces/test_mcp_cli_contract.py impide que CLI y MCP se separen: un comando nuevo sin clasificar en MCP_SURFACE rompe la suite. La instalación por stdio es deskops mcp install, que registra el servidor con claude mcp add.
