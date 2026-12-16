---
sldb:
  by: agent
  at: '2026-12-16T16:47:21Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: sldb
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-16T13:47:20'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Los ids de nodo de sldb pasan de sldb:// a direcciones canonicas (AD04)

_Describe the incoming message with enough evidence to triage._

JP aprobo AD04 el 2026-12-16. Los ids del grafo de sldb cambian: sldb://document/M:n -> st/M/n; sldb://section/M:n#p -> st/M/n#p; sldb://model/M -> st/M; sldb://field/M.f -> st/M/@f; sldb://semantic_tag/t -> se/t; sldb://store -> st; sldb://relation_type/n -> st/RelationTypeDoc/n; sldb://file/p -> file:p; sldb://anchor/s -> anchor:s. sldb:// se sigue aceptando como entrada. En deskops el unico archivo de codigo (fuera de tests) que arma o corta ids a mano es deskops/core/lifecycle.py: que use sldb.api.kind, sldb.api.bare y sldb.api.doc_node_id, que funcionan antes y despues del cambio. Los tests que comparan ids literales cambian cuando entre AD04; aviso el sha.
