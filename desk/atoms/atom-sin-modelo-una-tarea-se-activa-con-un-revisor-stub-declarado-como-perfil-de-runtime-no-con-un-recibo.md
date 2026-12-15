---
sldb:
  by: agent
  at: '2026-12-15T17:03:42Z'
  authority: generated
  via: create_document
id: atom-sin-modelo-una-tarea-se-activa-con-un-revisor-stub-declarado-como-perfil-de-runtime-no-con-un-recibo
title: Sin modelo, una tarea se activa con un revisor stub declarado como perfil de
  runtime, no con un recibo humano
five_wh_one_plus: how
tags: []
pointers: []
---

# Sin modelo, una tarea se activa con un revisor stub declarado como perfil de runtime, no con un recibo humano

## Answer

Las reglas de activación exigen recibos preflight (y bundle en task.code) con engine distinto de human, así que un preflight o bundle registrado a mano con deskops review record --operator documenta la revisión pero nunca activa la tarea. Donde no hay un modelo (un escenario de CI, el quickstart, un desk de prueba) se declara un RuntimeProfileDoc cuyo binary es un stub que imprime las secciones del revisor (deskops add runtime-profile --from-yaml <archivo>) y se corre deskops review preflight|bundle <tarea> --engine <id del perfil>; el recibo lleva ese engine y, una vez dispuesto accepted, la tarea avanza.
