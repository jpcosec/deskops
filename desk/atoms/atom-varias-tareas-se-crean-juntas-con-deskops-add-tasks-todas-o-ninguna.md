---
sldb:
  by: agent
  at: '2026-12-18T07:11:31Z'
  authority: generated
  via: create_document
id: atom-varias-tareas-se-crean-juntas-con-deskops-add-tasks-todas-o-ninguna
title: Varias tareas se crean juntas con deskops add tasks, todas o ninguna
five_wh_one_plus: how
tags:
- system:deskops
- topic:workflow
pointers: []
---

# Varias tareas se crean juntas con deskops add tasks, todas o ninguna

## Answer

deskops add tasks <archivo.yml> recibe una lista de mapas con los mismos campos de add task --from-yaml. Crea las tareas en orden de dependencias, así que una puede depender de otra de la misma lista, y todo pasa en una sola transacción del store. Si una falla, no queda ninguna creada ni se borra ningún ítem del cajón, y el error dice 'task N (<id>): <causa>'. Una macro con sus micro se da de alta así: la task.aggregate con depends_on a sus hijas.
