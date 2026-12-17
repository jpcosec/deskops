---
name: navigates_to
direction: directed
cardinality: many_to_many
axis: WHEN
source_types:
- InterfaceActionDoc
target_types:
- InterfaceScreenDoc
- InterfaceStateDoc
condition: ''
---

# Navigates to

## Description

The interface action leads to the target screen, view or state (an IFML navigation flow). An action that navigates nowhere stays where it was.