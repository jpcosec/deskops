---
sldb:
  by: agent
  at: '2026-12-15T21:34:32Z'
  authority: generated
  via: create_document
id: atom-deskops-es-un-paquete-sobre-sldb-api-y-no-importa-internos-de-sldb
title: deskops es un paquete sobre sldb.api y no importa internos de sldb
five_wh_one_plus: what
tags:
- system:deskops
- system:sldb
- topic:architecture
pointers: []
---

# deskops es un paquete sobre sldb.api y no importa internos de sldb

## Answer

deskops es un paquete construido sobre sldb y su única puerta estable al store es sldb.api: ningún módulo de deskops importa submódulos internos de sldb, salvo la ruta rápida del residente en deskops/surfaces/cli/thin.py (sldb.resident), que existe para arrancar en milisegundos sin pagar el import de sldb.api. tests/arquitectura/test_sldb_solo_por_api.py hace cumplir la regla y borra las excepciones que dejan de usarse. Lo genérico que sldb no tiene se le pide por su inbox; no se reimplementa en deskops.
