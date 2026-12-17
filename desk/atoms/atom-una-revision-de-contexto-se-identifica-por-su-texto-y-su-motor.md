---
sldb:
  by: agent
  at: '2026-12-17T18:40:30Z'
  authority: generated
  via: create_document
id: atom-una-revision-de-contexto-se-identifica-por-su-texto-y-su-motor
title: Una revisión de contexto se identifica por su texto y su motor
five_wh_one_plus: how
tags: []
pointers:
- code:deskops/core/review.py::_pi_model
- code:deskops/core/review.py::_attempt_engine
---

# Una revisión de contexto se identifica por su texto y su motor

## Answer

Cada revisión (preflight, bundle) guarda en su manifest el modelo que de verdad la hizo, leído de la invocación, y el id del motor. El tope de intentos y la regla de no repetir un texto ya revisado se cuentan por motor: revisar el mismo texto con otro modelo es una revisión nueva, porque cada modelo comete errores de interpretación distintos.
