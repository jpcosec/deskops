---
sldb:
  by: agent
  at: '2026-12-18T05:55:00Z'
  authority: generated
  via: create_document
id: atom-la-maquina-de-una-tarea-es-su-tag-host-valor-y-list-tasks-la-muestra-y-filtra
title: La máquina de una tarea es su tag host:<valor> y list tasks la muestra y filtra
five_wh_one_plus: where
tags:
- system:deskops
- topic:workflow
pointers: []
---

# La máquina de una tarea es su tag host:<valor> y list tasks la muestra y filtra

## Answer

Una tarea dice en qué máquina corre con un tag host:<valor> (namespace host). deskops list tasks da a cada tarea un campo host con ese valor (el primero en orden alfabético si hay varios; null si no tiene o si es host:none) y --host <valor> filtra por él; --host none deja las que no tienen máquina.
