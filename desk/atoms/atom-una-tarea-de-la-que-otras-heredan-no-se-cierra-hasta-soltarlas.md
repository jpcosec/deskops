---
sldb:
  by: agent
  at: '2026-12-18T06:50:36Z'
  authority: generated
  via: create_document
id: atom-una-tarea-de-la-que-otras-heredan-no-se-cierra-hasta-soltarlas
title: Una tarea de la que otras heredan no se cierra hasta soltarlas
five_wh_one_plus: how_not
tags:
- system:deskops
- topic:workflow
pointers: []
---

# Una tarea de la que otras heredan no se cierra hasta soltarlas

## Answer

Cerrar una tarea la borra del desk, y sus herederas perderían los campos que toman de ella por inherits_from. Por eso closeout commit, supersede, resolved-by y retire se niegan mientras otra tarea del store la tenga en su inherits_from, y nombran a las herederas: primero se les quita el vínculo (deskops edit task <heredera> inherits_from) y después se cierra.
