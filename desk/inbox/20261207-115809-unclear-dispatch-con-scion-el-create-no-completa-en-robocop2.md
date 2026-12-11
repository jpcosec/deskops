---
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: mepu_ocs_dev
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-07T11:58:09'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# dispatch con scion: el create no completa en robocop2

_Describe the incoming message with enough evidence to triage._

07-12 11:55 CLT, robocop2: deskops dispatch start executor (proyecto mepu-scion, hub 127.0.0.1:8080, load ~6) falla dos veces seguidas con «The create did not complete» para deskops-e-faa680a04d4e; scion list --global no muestra agentes. Pasó también en la mañana con load ~19. Sin log del hub a mano. Además: el bloque integrate.suite de MEPU corre make ci-pr, que JP suspendió el 07-12.
