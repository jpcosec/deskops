---
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: Chatbot_Infra
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-01T14:04:28'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# el índice runs/subagents no se ve entre máquinas

_Describe the incoming message with enough evidence to triage._

Falta: el índice runs/subagents no se ve entre máquinas. Los ejecutores deskops-e-* de robocop2 (8 worktrees en Chatbot_Infra, 27 en mepu) no aparecen en el desk de la máquina local; hay que entrar por ssh a mirar worktrees para saber qué quedó sin cosechar. Pedido: índice de corridas consultable entre máquinas o versionado. Origen: Chatbot_Infra, integración 2026-12-01.
