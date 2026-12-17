---
name: belongs_to
direction: directed
cardinality: many_to_one
axis: WHERE
source_types:
- InterfaceControlDoc
- InterfaceActionDoc
- InterfaceViewDoc
- InterfaceStateDoc
- InterfaceInstanceDoc
target_types:
- InterfaceScreenDoc
- InterfaceInstanceDoc
- InterfaceMachineDoc
condition: ''
---

# Belongs to

## Description

Containment in the interface (IFML view containers). A control, an action, a view, a state or an instance has exactly one owner; the owner of an action is its view, whether or not a control exists yet.