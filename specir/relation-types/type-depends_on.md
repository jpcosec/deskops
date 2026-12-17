---
name: depends_on
direction: directed
cardinality: many_to_many
axis: WHAT
source_types:
- PieceDoc
target_types:
- PieceDoc
condition: ''
---

# Depends on

## Description

The piece imports code of the target piece (an absolute import of its top-level package; a relative import stays inside the piece, a conditional or nested one counts). It is the fact an architecture invariant forbids or requires, such as "graph_ui does not depend on pron". The edge lists where each import is in `attributes.sitios`.