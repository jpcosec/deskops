---
sldb:
  by: agent
  at: '2026-12-11T23:01:12Z'
  authority: generated
  via: create_document
id: atom-decisiones-de-jp-del-2026-12-11-sobre-el-orden-de-e1-e3-el-board-e2-y-traderbot
title: Decisiones de JP del 2026-12-11 sobre el orden de E1-E3, el board, E2 y TraderBot
five_wh_one_plus: what
tags:
- system:deskops
provenance: JP aprobó las recomendaciones de la revisión del desk (sala/2026-12-11-revision-desks/revision.md),
  2026-12-11
pointers: []
---

# Decisiones de JP del 2026-12-11 sobre el orden de E1-E3, el board, E2 y TraderBot

## Answer

1) E3 sigue primero y E1 (refactor por capas) va después, cuando quede menos código que mover; reemplaza el orden de D2. 2) La lista de tareas del board sale del store; Board.md queda solo con la definición de las fases. 3) La fase es un campo de la tarea y se edita con deskops edit task; no hay comando para crear fases ni moverles tareas. 4) E2 (operaciones como herramientas MCP) espera a que sldb ejecute su taxonomía de comandos servida por fastmcp, y después se replanifica. 5) TraderBot migra sus task_type viejos con desk update --apply y después se borra el código de migración de deskops.
