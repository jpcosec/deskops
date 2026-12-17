---
name: deploys
direction: directed
cardinality: many_to_many
axis: WHERE
source_types:
- EnvironmentDoc
target_types:
- PieceDoc
condition: ''
---

# Deploys

## Description

The environment runs the piece.