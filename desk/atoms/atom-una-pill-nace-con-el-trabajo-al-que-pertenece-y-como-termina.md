---
sldb:
  by: agent
  at: '2026-12-18T07:37:32Z'
  authority: generated
  via: save_document_payload
id: atom-una-pill-nace-con-el-trabajo-al-que-pertenece-y-como-termina
title: Una pill nace con el trabajo al que pertenece y cómo termina
five_wh_one_plus: how
tags:
- system:deskops
- topic:workflow
pointers: []
---

# Una pill nace con el trabajo al que pertenece y cómo termina

## Answer

deskops add pill exige --work (el id de una tarea del store o la ruta de un plan bajo desk/drawer/plans/) y --exit (code, atom o delete): una pill es conocimiento transitorio de un trabajo y declara desde que nace si al cerrarse fluye al código, a un átomo o se borra. closeout verify lista en pill_notices las pills cuyo trabajo es la tarea que cierra, con su exit; deskops doctor alerta cada pill cuyo trabajo ya no existe y cuenta las pills viejas sin work. Hasta el M7 de specIR, exit=atom se cumple con deskops add atom en el desk, y specIR lo lleva a kimun en su migración (agrega la fila en m3-grupos.yaml). Desde M7, exit=atom es declarar en el proyecto kimun de specIR (kimun declare add), con la clase según el grupo y prov:wasDerivedFrom hacia la pill.
