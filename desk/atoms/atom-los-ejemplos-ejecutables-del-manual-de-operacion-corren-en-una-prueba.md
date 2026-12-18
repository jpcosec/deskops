---
sldb:
  by: agent
  at: '2026-12-18T08:34:35Z'
  authority: generated
  via: create_document
id: atom-los-ejemplos-ejecutables-del-manual-de-operacion-corren-en-una-prueba
title: Los ejemplos ejecutables del manual de operación corren en una prueba
five_wh_one_plus: how
tags:
- system:deskops
- topic:workflow
pointers: []
---

# Los ejemplos ejecutables del manual de operación corren en una prueba

## Answer

Un bloque de docs/operator-manual.md que abre con 'bash runnable' es un ejemplo que tests/deskops/test_manual_ejecutable.py corre en orden en un repo de prueba con HOME propio y el deskops de este checkout. Si un comando cambia, el bloque se reescribe en el mismo cambio o el test falla con el número de bloque y su salida. Un ejemplo que solo ilustra y no corre va en un bloque bash sin la marca.
