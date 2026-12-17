---
name: owned_by
direction: directed
cardinality: many_to_one
axis: WHERE
source_types:
- InterfaceActionDoc
- ApiOperationDoc
target_types:
- PieceDoc
condition: ''
---

# Owned by

## Description

The service or package that provides, or has to provide, what the action or operation needs.