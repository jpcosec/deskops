---
sldb:
  by: agent
  at: '2026-12-18T12:49:01Z'
  authority: generated
  via: create_document
id: atom-el-presupuesto-de-tiempo-de-una-tarea-es-una-alerta-del-cierre-no-una-compuerta
title: El presupuesto de tiempo de una tarea es una alerta del cierre, no una compuerta
five_wh_one_plus: how
tags:
- system:deskops
- topic:workflow
pointers: []
---

# El presupuesto de tiempo de una tarea es una alerta del cierre, no una compuerta

## Answer

Con time_budget_minutes en la config del desk, deskops closeout verify alerta por cada corrida terminada de la tarea (RunDoc, de started_at a ended_at) que tardó más, y dice qué parte fue validación si el result.json de la corrida trae validation_seconds. Sirve para ver cuándo una micro gasta su tiempo en pruebas que tocan a la fase final de la macro. Nunca bloquea el cierre.
