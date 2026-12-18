---
sldb:
  by: agent
  at: '2026-12-18T04:06:57Z'
  authority: generated
  via: create_document
id: atom-deskops-listen-corre-los-hooks-que-disparan-las-escrituras-del-store
title: deskops listen corre los hooks que disparan las escrituras del store
five_wh_one_plus: how
tags: []
pointers: []
---

# deskops listen corre los hooks que disparan las escrituras del store

## Answer

Un modelo declara __hooks__ = [{name, on, when, run}] (on: create, update, delete o move; when: predicado sobre el payload). sldb.api.hooks_due dice qué hooks disparan los eventos desde un cursor y no corre nada. deskops listen los corre sin shell, con variables DESKOPS_HOOK, DESKOPS_SUBJECT, DESKOPS_MODEL, DESKOPS_NAME y DESKOPS_EVENT, y guarda el cursor en .sldb/runtime/deskops-listen.cursor. Los cambios del código anclado (sldb.anchor.<estado>, al correr sldb anchors check) disparan los anchor_hooks = [{name, states, run}] de desk/config.json. Código: deskops/operations/oyente.py.
