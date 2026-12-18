---
sldb:
  by: agent
  at: '2026-12-18T08:10:49Z'
  authority: generated
  via: create_document
id: atom-un-documento-de-deskops-nombra-solo-comandos-que-existen-y-un-test-lo-comprueba
title: Un documento de deskops nombra solo comandos que existen, y un test lo comprueba
five_wh_one_plus: how_not
tags:
- system:deskops
- topic:workflow
pointers: []
---

# Un documento de deskops nombra solo comandos que existen, y un test lo comprueba

## Answer

README, docs/ y la skill deskops-workflow no nombran en su código un comando ni un subcomando de deskops que el CLI no tenga. tests/deskops/test_docs_nombran_comandos_vivos.py arma la superficie desde las operaciones de deskops/operations/interface.py y falla por cada 'deskops <cmd> [<sub>]' muerto. Cuando se retira un comando se borra o reescribe su documentación en el mismo cambio, sin notas de 'retirado'.
