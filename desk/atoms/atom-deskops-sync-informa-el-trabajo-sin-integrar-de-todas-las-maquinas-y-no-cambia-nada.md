---
sldb:
  by: agent
  at: '2026-12-21T22:31:06Z'
  authority: generated
  via: create_document
id: atom-deskops-sync-informa-el-trabajo-sin-integrar-de-todas-las-maquinas-y-no-cambia-nada
title: deskops sync informa el trabajo sin integrar de todas las máquinas y no cambia
  nada
five_wh_one_plus: what
tags:
- system:deskops
- topic:workflow
pointers: []
---

# deskops sync informa el trabajo sin integrar de todas las máquinas y no cambia nada

## Answer

deskops sync recorre los repos de sync.roots en esta máquina y en las de sync.hosts y da una fila por repo y máquina: al_dia, aplicable, requiere_decision o no_revisado, con sus causas. No hace fetch ni escribe: las puntas de las ramas y los PRs se leen de GitHub con la cuenta de cada organización. Un PR integrado se reconoce por su commit de cabeza, porque tras un squash la rama parece pendiente. Lo que no se pudo leer es no_revisado, nunca al_dia. El desk de un checkout atrasado no se juzga hasta que avance.
