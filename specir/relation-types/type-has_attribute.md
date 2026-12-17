---
name: has_attribute
direction: directed
cardinality: one_to_many
axis: WHAT
source_types:
- DomainEntityDoc
target_types:
- EntityAttributeDoc
condition: ''
---

# Has attribute

## Description

The domain entity carries the attribute (a field its model declares). TableDoc.columns is the database's view of the same fields and does not replace this edge, which stays at the entity's own names and field types.