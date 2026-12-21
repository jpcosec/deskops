---
sldb:
  by: agent
  at: '2026-12-21T22:31:21Z'
  authority: generated
  via: create_document
id: atom-la-sonda-de-deskops-sync-no-depende-del-deskops-instalado-en-la-maquina-remota
title: La sonda de deskops sync no depende del deskops instalado en la máquina remota
five_wh_one_plus: why
tags:
- system:deskops
- topic:workflow
pointers: []
---

# La sonda de deskops sync no depende del deskops instalado en la máquina remota

## Answer

Las máquinas tienen versiones distintas de deskops, y alguna puede no arrancar. Por eso deskops/sync_probe.py usa solo la biblioteca estándar y git, y se envía por stdin a ssh <host> python3 -: una máquina atrasada igual responde, y su atraso es justamente lo que hay que informar.
