---
sldb:
  by: agent
  at: '2026-12-22T02:44:24Z'
  authority: generated
  via: create_document
id: atom-deskops-worktrees-finish-mergea-y-borra-solo-los-worktrees-que-no-pierden-nada
title: deskops worktrees finish mergea y borra solo los worktrees que no pierden nada
five_wh_one_plus: what
tags:
- system:deskops
- topic:workflow
pointers: []
---

# deskops worktrees finish mergea y borra solo los worktrees que no pierden nada

## Answer

deskops worktrees finish trabaja en un repo de esta máquina. Sin --apply solo dice qué haría con cada worktree y por qué deja los demás. Con --apply mergea con squash, uno a la vez, el PR que no es borrador, cuya cabeza es el commit del worktree y que GitHub da por listo con sus checks en verde; después borra el worktree y su rama local. También borra los ya integrados y los que no tienen commits propios, y limpia los registros de carpetas que ya no existen. Un worktree con cambios sin commitear, archivos ignorados que no sean caché, submódulos con trabajo, bloqueado o en uso por un proceso se queda. Un repo sin checks no se mergea solo, aunque GitHub lo dé por CLEAN.
