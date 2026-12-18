---
sldb:
  by: agent
  at: '2026-12-18T11:18:50Z'
  authority: generated
  via: create_document
id: atom-el-cierre-de-una-tarea-viaja-en-su-pr-y-pr-check-base-lo-exige
title: El cierre de una tarea viaja en su PR y pr check base lo exige
five_wh_one_plus: how
tags:
- system:deskops
- topic:workflow
pointers: []
---

# El cierre de una tarea viaja en su PR y pr check base lo exige

## Answer

Cuando el trabajo entra por PR, deskops closeout commit corre en la rama del PR después del commit de código, así el borrado de la tarea viaja con el código. En CI, deskops pr check --pr <N> --base origin/<rama> rechaza el PR si borra de desk/tasks una tarea que nombra como origen sin un commit de cierre del mismo PR (trailers Task-Id y Closeout-Mode en base..HEAD). Una tarea que el PR no borra sigue abierta. Después de integrar, deskops reconcile lista la que entró sin cerrar.
