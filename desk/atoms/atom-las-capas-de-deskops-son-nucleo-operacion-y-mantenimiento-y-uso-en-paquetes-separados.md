---
sldb:
  by: agent
  at: '2026-12-15T21:34:25Z'
  authority: generated
  via: create_document
id: atom-las-capas-de-deskops-son-nucleo-operacion-y-mantenimiento-y-uso-en-paquetes-separados
title: Las capas de deskops son núcleo, operación y mantenimiento, y uso, en paquetes
  separados
five_wh_one_plus: what
tags:
- system:deskops
- topic:architecture
- layer:core
pointers: []
---

# Las capas de deskops son núcleo, operación y mantenimiento, y uso, en paquetes separados

## Answer

deskops se ordena en tres capas que viven en paquetes: núcleo en deskops.core (modelos del workflow, ciclo de vida, reglas y compuertas, documentos del desk y vistas del núcleo, sin git, subprocesos ni lanzadores); operación y mantenimiento en deskops.ops (doctor, bootstrap e init, scaffold, migraciones, registro de repos, grafo y selección de tests dirigidos), que puede usar core y adaptadores de runtime; y uso, partido en deskops.runtime (lo que toca el mundo: git, scion, paseo, herdr, cola, dispatch e integrate, sin decidir workflow), deskops.operations (la fachada DeskopsOperations, una operación por verbo, que componen CLI y MCP) y deskops.surfaces (CLI en surfaces.cli, MCP en surfaces.mcp_extension/mcp_surface y vistas en surfaces.view, que llegan a core/ops/runtime solo por operations salvo tipos y datos allowlisteados de core). deskops.data (semillas de lifecycle, reglas, templates y vistas) y deskops.testing (harness público para suites ajenas) no son una capa de uso. Los contratos de import-linter de pyproject.toml y tests/arquitectura/test_import_contracts.py hacen cumplir esta separación.
