---
sldb:
  by: agent
  at: '2026-12-18T07:04:40Z'
  authority: generated
  via: create_document
id: atom-una-tarea-apunta-a-su-item-de-cajon-por-git-y-el-item-se-borra
title: Una tarea apunta a su ítem de cajón por git, y el ítem se borra
five_wh_one_plus: how
tags:
- system:deskops
- topic:workflow
pointers: []
---

# Una tarea apunta a su ítem de cajón por git, y el ítem se borra

## Answer

add task --from-drawer guarda en from_drawer '<ruta>@<sha>', con el último commit del ítem, y se niega si el ítem tiene cambios sin commitear. Un ítem de desk/drawer/tasks/ se borra en el mismo commit que crea la tarea; un plan de desk/drawer/plans/ se conserva. deskops origin <tarea> devuelve la ruta, el commit y el texto del ítem leído con git show. Así el cajón no guarda legados y la genealogía de la tarea sigue en git.
