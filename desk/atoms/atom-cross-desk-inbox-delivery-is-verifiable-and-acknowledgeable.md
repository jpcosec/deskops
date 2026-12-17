---
sldb:
  by: agent
  at: '2026-12-17T20:04:53Z'
  authority: generated
  via: save_document_payload
id: atom-cross-desk-inbox-delivery-is-verifiable-and-acknowledgeable
title: Cross-desk inbox delivery is verifiable and acknowledgeable
five_wh_one_plus: what
tags: []
pointers: []
---

# Cross-desk inbox delivery is verifiable and acknowledgeable

## Answer

La entrega de una nota a otro desk es verificable: message send devuelve un resultado estructurado con el commit en el repo de destino. message ack atiende la nota: la borra y anota el motivo en desk/retirements.jsonl, así que el borrado y su razón quedan en git. Un documento de ejecución termina borrado; la nota no se guarda cerrada.
