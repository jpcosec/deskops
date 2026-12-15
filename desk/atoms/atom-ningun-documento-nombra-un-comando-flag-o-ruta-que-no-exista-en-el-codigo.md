---
sldb:
  by: agent
  at: '2026-12-15T21:34:45Z'
  authority: generated
  via: create_document
id: atom-ningun-documento-nombra-un-comando-flag-o-ruta-que-no-exista-en-el-codigo
title: Ningún documento nombra un comando, flag o ruta que no exista en el código
five_wh_one_plus: how_not
tags:
- system:deskops
- topic:documentation
- topic:cli
pointers: []
---

# Ningún documento nombra un comando, flag o ruta que no exista en el código

## Answer

Un doc de deskops no afirma un deskops <comando> <subcomando>, un flag o una ruta que el código no tenga: los comandos se comprueban contra el parser (deskops.surfaces.cli.main.build_parser, el mismo que imprime deskops --help) y las rutas con test -e contra el checkout. Si una afirmación no tiene átomo que la sostenga o contradice al código, se crea el átomo antes de escribirla en el doc o se retira la afirmación; nunca se deja en el doc una orden que no existe salvo para decir explícitamente que no existe (por ejemplo, que no hay verbo de merge de desks y que unirlos es una receta).
