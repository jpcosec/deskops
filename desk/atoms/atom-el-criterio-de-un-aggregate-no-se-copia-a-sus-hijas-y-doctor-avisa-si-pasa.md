---
sldb:
  by: agent
  at: '2026-12-18T06:54:22Z'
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

Una tarea hija de una task.aggregate (la hereda por inherits_from, o el aggregate la lista en su depends_on) no repite el Done When ni los comandos de Validation del aggregate, ni valida con comandos pesados (navegador, e2e, capturas, make check, mutaciones, mediciones): eso corre una sola vez en la fase final de la macro, y cada hija valida con lo más chico que la cubre. deskops doctor emite una alerta por cada hija que repite el done_when o un comando de validation de su aggregate, y por cada hija cuya validation trae un patrón de heavy_validation (desk/config.json; si no está, la lista por defecto).
