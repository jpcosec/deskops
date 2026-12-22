---
sldb:
  by: agent
  at: '2026-12-22T02:43:50Z'
  authority: generated
  via: save_document_payload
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

deskops sync recorre los repos de sync.roots en esta máquina y en las de sync.hosts y da una fila por proyecto (su repo en GitHub): al_dia, aplicable, requiere_decision o no_revisado, con sus causas. Dentro van sus copias, que son los clones de su rama principal en cada máquina, y sus worktrees, cada uno activo, terminado, base, fantasma, abandonado o no_revisado. No hace fetch ni escribe: las puntas de las ramas y los PRs se leen de GitHub con la cuenta de cada organización. Un PR integrado se reconoce por su commit de cabeza, porque tras un squash la rama parece pendiente. Lo que no se pudo leer es no_revisado, nunca al_dia. El desk de una copia atrasada no se juzga hasta que avance.
