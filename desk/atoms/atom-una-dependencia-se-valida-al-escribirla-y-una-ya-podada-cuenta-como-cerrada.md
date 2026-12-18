---
sldb:
  by: agent
  at: '2026-12-18T06:05:16Z'
  authority: generated
  via: create_document
id: atom-una-dependencia-se-valida-al-escribirla-y-una-ya-podada-cuenta-como-cerrada
title: Una dependencia se valida al escribirla y una ya podada cuenta como cerrada
five_wh_one_plus: how
tags:
- system:deskops
- topic:workflow
pointers: []
---

# Una dependencia se valida al escribirla y una ya podada cuenta como cerrada

## Answer

add task y edit de depends_on rechazan un id que no es una tarea del store en ese momento. Después, si la dependencia desaparece es porque se cerró y el prune la borró, y la regla de activación all(depends_on: status = closed) la cuenta como cerrada (sldb evalúa all() como verdadero sobre vacío). Aparte, el archivo de la propia tarea y sus recibos en desk/reviews/<id>/ no cuentan como evidencia de documento al cerrar.
