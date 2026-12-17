---
sldb:
  by: agent
  at: '2026-12-17T19:37:08Z'
  authority: generated
  via: create_document
id: atom-un-perfil-de-revisor-sin-instrucciones-de-sistema-se-rechaza-antes-de-correr
title: Un perfil de revisor sin instrucciones de sistema se rechaza antes de correr
five_wh_one_plus: how_not
tags: []
pointers:
- code:deskops/core/review.py::ContextReviewer._argv
---

# Un perfil de revisor sin instrucciones de sistema se rechaza antes de correr

## Answer

Una revisión de contexto no corre con un perfil que no entrega las instrucciones de sistema al modelo: sin ellas el modelo no sabe qué secciones se piden y el recibo parece un fallo del modelo. deskops la rechaza antes de lanzar el modelo y nombra el perfil y la clave que falta.
