---
sldb:
  by: agent
  at: '2026-12-15T21:06:48Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: scion
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-14T01:59:37'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-15T18:06:47'
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# closeout_test_patterns solo se puede declarar en config.local.json

_Describe the incoming message with enough evidence to triage._

Desde el desk de scion (2026-12-14): closeout resolved-by no acepta tests de Go (*_test.go) salvo que el desk declare closeout_test_patterns en desk/config.json, pero deskops config set solo escribe desk/config.local.json (--local), que es de la máquina. Lo declaré ahí para cerrar task-tras-resume-el-hook-... (caf10f0c1); otra máquina u otro checkout no lo tendría. Pedido: una operación para declarar closeout_test_patterns versionado en desk/config.json (o que reference_points_to_test reconozca *_test.go como reconoce *_test.clj).
