---
# unclear | suggestion | alert
kind: alert
# e.g., other_repo
sender_project: ftcourier
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-12T06:13:01'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# desk migrate falla en ftcourier_chatbots: RoutineDoc no existe en deskops.models

_Describe the incoming message with enough evidence to triage._

En /home/jp/AntonIA/repos/ft_courier/ftcourier_chatbots, 'deskops doctor' dice 'Legacy desk detected ... Migrate with: deskops desk migrate', pero 'deskops desk migrate --root .' termina con SLDBModelError: Attribute 'RoutineDoc' not found in 'deskops.models'. El store de ese desk (layout de la limpieza 01-12, commit bb0abb5) todavía referencia RoutineDoc. Sin migrar, no se pueden registrar avances ni closeouts en ese desk (incluido 'deskops message send' desde ahí). Falta: que migrate adopte los RoutineDoc viejos o diga cómo quitarlos.
