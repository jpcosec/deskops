---
name: relates_to
direction: directed
cardinality: many_to_many
axis: WHAT
source_types:
- DomainEntityDoc
target_types:
- DomainEntityDoc
condition: ''
---

# Relates to

## Description

A relational attribute of the source entity points at the target entity. The edge carries the field in attributes.field and its cardinality in attributes.cardinality (one_to_one, many_to_one or many_to_many, as the declaring field dictates); the relation type itself allows any multiplicity because each field decides.