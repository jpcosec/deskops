---
sldb:
  by: agent
  at: '2026-12-17T23:26:33Z'
  authority: generated
  via: create_document
id: atom-una-nota-del-inbox-sin-cuerpo-se-rechaza-antes-de-escribir-nada
title: Una nota del inbox sin cuerpo se rechaza antes de escribir nada
five_wh_one_plus: how
tags: []
pointers:
- code:deskops2/operations/mensajes.py::message_send
---

# Una nota del inbox sin cuerpo se rechaza antes de escribir nada

## Answer

message send rechaza un cuerpo vacío o solo de espacios con un error que lo nombra, sin crear la nota ni tocar el desk destino.
