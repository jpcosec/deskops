---
name: instance_of
direction: directed
cardinality: many_to_one
axis: WHAT
source_types:
- InterfaceInstanceDoc
target_types:
- InterfaceComponentDoc
condition: ''
---

# Instance of

## Description

The instance is a use of the library piece; counting these edges counts its reuse.