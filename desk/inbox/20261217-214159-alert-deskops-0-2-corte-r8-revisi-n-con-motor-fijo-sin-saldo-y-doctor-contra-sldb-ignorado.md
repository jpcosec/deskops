---
sldb:
  by: agent
  at: '2026-12-18T00:42:12Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: alert
# e.g., other_repo
sender_project: mepu_ocs_dev
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-17T21:41:59'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# deskops 0.2 (corte R8): revisión con motor fijo sin saldo y doctor contra .sldb/ ignorado

_Describe the incoming message with enough evidence to triage._

Desde MEPU, 17-12 ~21:35, justo después del corte R8.
1) 'review preflight' y 'review bundle' ya no aceptan --engine: operations/review.py fija _ENGINE = runtime-pi-deepseek-flash, que hoy responde 402 Insufficient Balance. Toda revisión sale incomplete y una tarea task.code ya integrada no pasa la compuerta de cierre. En MEPU el revisor que funciona es runtime-pi-openrouter-free-nemotron-lightning-revisor-aislado (o Haiku); pedimos volver a elegir el motor (opción o config del desk). Por ahora cerré RT-5 con 'closeout resolved-by' (ancestro + test), que no pide revisiones.
2) 'deskops doctor' da error stores/declaration_ignored porque el .gitignore de MEPU ignora .sldb/ entero. Eso es una decisión de JP del 07-12 (el store chocaba en cada merge y se regenera). O doctor la acepta como configuración del repo, o hay que acordar con JP qué parte del store vuelve a git.
