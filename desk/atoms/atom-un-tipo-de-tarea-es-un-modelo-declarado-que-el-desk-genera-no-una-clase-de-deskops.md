---
sldb:
  by: agent
  at: '2026-12-18T05:19:03Z'
  authority: generated
  via: create_document
id: atom-un-tipo-de-tarea-es-un-modelo-declarado-que-el-desk-genera-no-una-clase-de-deskops
title: Un tipo de tarea es un modelo declarado que el desk genera, no una clase de
  deskops
five_wh_one_plus: how
tags:
- system:deskops
- topic:workflow
pointers: []
---

# Un tipo de tarea es un modelo declarado que el desk genera, no una clase de deskops

## Answer

Los tipos de tarea (task.code, task.docs y los demás) se declaran como datos en deskops/data/task_types.yaml y sldb los genera en sldb_generated/ de cada repo; task.refactor hereda de TaskCodeDoc y el resto de TaskDoc. deskops encuentra un tipo entre los modelos registrados del store que heredan de TaskDoc, así un desk agrega su propio tipo (por ejemplo task.ui con campos extra) declarándolo, sin tocar Python de deskops. La UI pide a deskops schema los campos que el tipo agrega y los muestra y edita sin nombrar ningún tipo.
