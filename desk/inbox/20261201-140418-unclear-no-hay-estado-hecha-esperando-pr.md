---
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: Chatbot_Infra
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-01T14:04:18'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# no hay estado 'hecha, esperando PR'

_Describe the incoming message with enough evidence to triage._

Falta: no hay estado 'hecha, esperando PR' en una tarea. Una rama terminada, en verde y pusheada pero sin PR (el clasificador negó gh pr create) queda 'draft' y el board no distingue pendiente de lista para integrar. En Chatbot_Infra, DEVREF-1..6, SIN-BASIC-1, DIAG-* y RBE-ENTRADA esperaron así dos días. Pedido: un estado o campo (p. ej. listo_en_rama) que el board muestre y que se cierre al integrar. Origen: Chatbot_Infra, integración 2026-12-01.
