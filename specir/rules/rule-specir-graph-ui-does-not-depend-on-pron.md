---
subject: model <= PieceDoc
where: title = "graph_ui"
condition: 'none(rel:depends_on: title = "pron")'
severity: error
moment: on_check
message: graph_ui depends on pron, which is archived (sldb ADR pron-is-archived).
  The depends_on edge lists each import in attributes.sitios.
---

# graph_ui does not depend on pron