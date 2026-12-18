---
sldb:
  by: agent
  at: '2026-12-18T09:50:04Z'
  authority: generated
  via: create_document
id: atom-deskops-reconcile-y-doctor-avisan-la-tarea-integrada-que-sigue-abierta
title: deskops reconcile y doctor avisan la tarea integrada que sigue abierta
five_wh_one_plus: how
tags:
- system:deskops
- topic:workflow
pointers: []
---

# deskops reconcile y doctor avisan la tarea integrada que sigue abierta

## Answer

deskops reconcile cruza el trailer Task-Id de los commits de la rama de integración (--branch, si no el upstream de HEAD, si no HEAD; sin fetch) con las tareas que siguen en desk/tasks, y lista cada una con el sha y el asunto de su commit más reciente. doctor da el mismo hallazgo como alerta. La salida es cerrar esa tarea con closeout commit en el momento: una tarea integrada no queda como pendiente.
