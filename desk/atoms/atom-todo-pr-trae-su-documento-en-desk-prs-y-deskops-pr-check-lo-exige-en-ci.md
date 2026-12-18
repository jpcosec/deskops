---
sldb:
  by: agent
  at: '2026-12-18T10:50:46Z'
  authority: generated
  via: create_document
id: atom-todo-pr-trae-su-documento-en-desk-prs-y-deskops-pr-check-lo-exige-en-ci
title: Todo PR trae su documento en desk PRS y deskops pr check lo exige en CI
five_wh_one_plus: how
tags:
- system:deskops
- topic:workflow
pointers: []
---

# Todo PR trae su documento en desk PRS y deskops pr check lo exige en CI

## Answer

Cada PR a la rama de integración trae desk/PRS/pr-<N>.md, un PRDoc de deskops con qué cambia y por qué, cómo se probó, qué queda pendiente y la tarea o nota de origen. En CI corre deskops pr check --pr <N>: falla si falta el documento, si no valida, si uno de esos tres textos está vacío o si un origen task-… no es ni fue una tarea (se busca en git porque la tarea cerrada se borra). Los cambios solo de desk van directo y no llevan documento.
