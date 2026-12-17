---
name: triggers
direction: directed
cardinality: many_to_many
axis: HOW
source_types:
- InterfaceControlDoc
- InterfaceStateDoc
target_types:
- InterfaceActionDoc
condition: ''
---

# Triggers

## Description

Using the control, or an event of the state, starts the interface action.