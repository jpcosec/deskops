---
sldb:
  by: agent
  at: '2026-12-15T22:01:01Z'
  authority: generated
  via: save_document_payload
id: atom-en-deskops-el-store-de-sldb-se-versiona-entero-y-solo-la-caché-se-ignora
title: En deskops solo store.yaml del store de sldb se versiona; el índice y la caché
  se ignoran
five_wh_one_plus: what
tags:
- system:deskops
- topic:store-layout
pointers: []
---

# En deskops solo store.yaml del store de sldb se versiona; el índice y la caché se ignoran

## Answer

Desde 32eb6950a (2026-12-07) solo .sldb/store.yaml se versiona: declara el store. .sldb/core/ guarda el índice SQLite derivado de sldb, se ignora en git y sldb stores build lo regenera tras clonar; .sldb_cache/ (hoy solo el lock entre procesos) también se ignora, y nada de .sldb/runtime/ se trackea. tests/ops/test_gitignore_policy.py hace cumplir esa política leyendo .gitignore y el índice de git. El id de este átomo conserva el nombre de la regla anterior (store versionado entero), que quedó reemplazada.
