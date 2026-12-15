---
sldb:
  by: agent
  at: '2026-12-15T21:35:16Z'
  authority: generated
  via: create_document
id: atom-los-bloques-bash-runnable-del-manual-del-operador-se-ejecutan-en-orden-contra-el-cli-real
title: Los bloques bash runnable del manual del operador se ejecutan en orden contra
  el CLI real
five_wh_one_plus: how
tags:
- system:deskops
- topic:documentation
- topic:testing
pointers: []
---

# Los bloques bash runnable del manual del operador se ejecutan en orden contra el CLI real

## Answer

El manual del operador (docs/operator-manual.md) marca con el info string bash runnable los bloques ejecutables; tests/arquitectura/test_operator_manual.py los extrae en orden y los corre en un repo git desechable con HOME aislado y un shim deskops que apunta a este checkout, exigiendo al menos 15 bloques. Los bloques bash a secas son ilustrativos (fallos esperados, alternativas destructivas o runtimes externos como Herdr) y no se ejecutan: por eso un comando que solo puede fallar o que necesita un servicio externo nunca se marca runnable.
