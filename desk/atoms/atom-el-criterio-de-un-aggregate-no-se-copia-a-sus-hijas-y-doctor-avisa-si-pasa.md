---
sldb:
  by: agent
  at: '2026-12-18T06:15:45Z'
  authority: generated
  via: save_document_payload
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

Una tarea hija no repite el Done When ni los comandos de Validation de la task.aggregate de la que hereda, ni valida con comandos pesados (navegador, e2e, capturas, make check, mutaciones, mediciones): eso corre una sola vez en la fase final de la macro, y cada hija valida con lo más chico que la cubre. deskops doctor emite una alerta por cada hija que repite el done_when o un comando de validation de su aggregate, y por cada hija cuya validation trae un patrón de heavy_validation (desk/config.json; si no está, la lista por defecto).
