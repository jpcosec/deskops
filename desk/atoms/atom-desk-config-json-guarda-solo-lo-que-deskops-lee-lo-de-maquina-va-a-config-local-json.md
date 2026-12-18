---
sldb:
  by: agent
  at: '2026-12-18T07:57:14Z'
  authority: generated
  via: create_document
id: atom-desk-config-json-guarda-solo-lo-que-deskops-lee-lo-de-maquina-va-a-config-local-json
title: desk/config.json guarda solo lo que deskops lee; lo de máquina va a config.local.json
five_wh_one_plus: where
tags:
- system:deskops
- topic:workflow
pointers: []
---

# desk/config.json guarda solo lo que deskops lee; lo de máquina va a config.local.json

## Answer

desk/config.json es versionado y guarda solo las claves que deskops lee (project_identity, dispatch, heavy_validation, unowned_target, queue_min_available_gb, queue_max_psi_avg60). Las rutas de la máquina y las credenciales van a desk/config.local.json, que no se versiona y se mezcla encima. deskops config set <clave.con.puntos> <valor> [--local] escribe uno u otro, y deskops doctor alerta toda clave de config.json que deskops no lee y toda ruta absoluta o URL con credenciales que haya en él.
