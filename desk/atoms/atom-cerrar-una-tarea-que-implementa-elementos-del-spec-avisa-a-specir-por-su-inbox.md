---
sldb:
  by: agent
  at: '2026-12-17T23:49:26Z'
  authority: generated
  via: create_document
id: atom-cerrar-una-tarea-que-implementa-elementos-del-spec-avisa-a-specir-por-su-inbox
title: Cerrar una tarea que implementa elementos del spec avisa a specIR por su inbox
five_wh_one_plus: how
tags: []
pointers:
- code:deskops2/operations/closeout.py::_avisar_spec
---

# Cerrar una tarea que implementa elementos del spec avisa a specIR por su inbox

## Answer

Una tarea nombra en references los elementos del spec que implementa como spec:<id>. Al cerrarla, deskops manda una nota al inbox de specIR con la tarea, el sha del cierre y los ids; specIR comprueba y avanza el estado. deskops no escribe en kimun.
