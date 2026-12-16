---
# unclear | suggestion | alert
kind: ⸢rev•kind⸥
# e.g., other_repo
sender_project: ⸢optrev•sender_project⸥
# e.g., target_repo
target_project: ⸢optrev•target_project⸥
# ISO 8601 timestamp
created_at: ⸢rev•created_at⸥
# open: the note is deleted on ack, never closed
status: ⸢rev•status⸥
# project identity that acknowledged the note
acknowledged_by: ⸢optrev•acknowledged_by⸥
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: ⸢optrev•acknowledged_at⸥
# why the note was acknowledged; empty when no reason was given
ack_reason: ⸢optrev•ack_reason⸥
# conversation thread/message the note came from, e.g. #hilo/1234
conversation_ref: ⸢optrev•conversation_ref⸥
---

# ⸢rev•title⸥

_Describe the incoming message with enough evidence to triage._

⸢rev,markdown•body⸥
