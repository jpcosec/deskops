---
sldb:
  by: agent
  at: '2026-12-18T06:10:51Z'
  authority: generated
  via: create_document
id: atom-el-criterio-de-un-aggregate-no-se-copia-a-sus-hijas-y-doctor-avisa-si-pasa
title: El criterio de un aggregate no se copia a sus hijas y doctor avisa si pasa
five_wh_one_plus: how_not
tags:
- system:deskops
- topic:workflow
pointers: []
---

# El criterio de un aggregate no se copia a sus hijas y doctor avisa si pasa

## Answer

Una tarea hija no repite el Done When ni los comandos de Validation de la task.aggregate de la que hereda: ese criterio (navegador, e2e, check completo) corre una sola vez en la fase final de la macro, y cada hija valida con lo más chico que la cubre. deskops doctor emite una alerta por cada hija que repite el done_when o comparte un comando de validation con su aggregate.
