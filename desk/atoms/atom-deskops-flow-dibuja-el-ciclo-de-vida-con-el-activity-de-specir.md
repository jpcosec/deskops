---
sldb:
  by: agent
  at: '2026-12-18T12:10:49Z'
  authority: generated
  via: create_document
id: atom-deskops-flow-dibuja-el-ciclo-de-vida-con-el-activity-de-specir
title: deskops flow dibuja el ciclo de vida con el activity de specIR
five_wh_one_plus: how
tags:
- system:deskops
- topic:workflow
pointers: []
---

# deskops flow dibuja el ciclo de vida con el activity de specIR

## Answer

deskops flow lee las aristas del ciclo de vida del desk (desk/lifecycle) y se las pasa a specir.visual.activity_from_edges, que arma el activity con un paso por ritual, ramas por arista y finales agrupados en cerrada y fuera, empezando en el ritual de entrada (start=). specIR lo renderiza a BPMN 2.0. deskops solo agrega las notas de activación por tipo y ubica las tareas abiertas en su ritual; no mantiene su propio constructor del diagrama.
