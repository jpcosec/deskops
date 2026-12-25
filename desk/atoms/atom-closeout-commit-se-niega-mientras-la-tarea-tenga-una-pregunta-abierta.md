---
sldb:
  by: agent
  at: '2026-12-25T06:59:26Z'
  authority: generated
  via: create_document
id: atom-closeout-commit-se-niega-mientras-la-tarea-tenga-una-pregunta-abierta
title: closeout commit se niega mientras la tarea tenga una pregunta abierta
five_wh_one_plus: how_not
tags:
- system:deskops
- topic:closeout
pointers: []
---

# closeout commit se niega mientras la tarea tenga una pregunta abierta

## Answer

No se cierra una tarea con preguntas sin responder: deskops closeout commit falla, antes de escribir o commitear, si existe un QuestionDoc con task igual al id de la tarea y status open; el error nombra cada pregunta por id y título y el arreglo es deskops answer <id> --text "<respuesta>". verify, supersede, resolved-by, retire y advance no lo comprueban.
