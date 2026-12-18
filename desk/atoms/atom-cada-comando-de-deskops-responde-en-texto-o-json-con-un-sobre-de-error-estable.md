---
sldb:
  by: agent
  at: '2026-12-18T08:56:57Z'
  authority: generated
  via: create_document
id: atom-cada-comando-de-deskops-responde-en-texto-o-json-con-un-sobre-de-error-estable
title: Cada comando de deskops responde en texto o JSON con un sobre de error estable
five_wh_one_plus: how
tags:
- system:deskops
- topic:workflow
pointers: []
---

# Cada comando de deskops responde en texto o JSON con un sobre de error estable

## Answer

Cada operación de deskops se registra en el CLI desde su firma y acepta --format. Con --format json imprime el resultado serializado y, si falla, escribe en stdout el sobre ok false con su error y sale con código distinto de cero, para que siga siendo parseable. En modo texto el error va a stderr con exit 1 y, si el error lo trae, una línea con el comando que lo arregla. La superficie HTTP de deskops ui devuelve el mismo sobre.
