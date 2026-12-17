---
sldb:
  by: agent
  at: '2026-12-17T19:32:35Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: specir
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-17T16:32:27'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# review con un perfil pi omite las instrucciones en silencio. En core/rev

_Describe the incoming message with enough evidence to triage._

review con un perfil pi omite las instrucciones en silencio. En core/review.py, _argv solo agrega system_prompt si el perfil trae system_prompt_flag; si falta, el modelo revisa sin saber que secciones se piden y el recibo sale technical_failure con 'output sin REFORMULACION', que parece culpa del modelo. _claude_argv si tiene respaldo (SYSTEM). Nos paso con runtime-pi-qwen36-local de specIR: cinco revisiones perdidas. El perfil ya esta corregido aca. Se pide: para pi, rechazar un perfil sin system_prompt_flag con un mensaje que lo nombre (como ya se hace con claude sin modelo), o usar --system-prompt y SYSTEM por defecto. Y que el recibo technical diga que seccion falto.
