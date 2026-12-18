---
sldb:
  by: agent
  at: '2026-12-18T12:01:50Z'
  authority: generated
  via: create_document
id: atom-un-campo-que-add-task-no-conoce-falla-en-vez-de-descartarse
title: Un campo que add task no conoce falla en vez de descartarse
five_wh_one_plus: how_not
tags:
- system:deskops
- topic:workflow
pointers: []
---

# Un campo que add task no conoce falla en vez de descartarse

## Answer

deskops add task con --from-yaml o con JSON posicional no descarta en silencio un campo que no es de tarea: falla con 'Task fields not known: <claves>'. Las pills del YAML se atan resolviéndolas como bind pill (deben existir y ser PillDoc). Un campo perdido sin aviso dejó seis tareas de specIR sin sus pills.
