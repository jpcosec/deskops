---
name: invokes
direction: directed
cardinality: many_to_many
axis: HOW
source_types:
- InterfaceActionDoc
- InterfaceScreenDoc
- InterfaceInstanceDoc
target_types:
- ApiOperationDoc
condition: ''
---

# Invokes

## Description

The action calls the API operation, or the view or instance reads it (IFML data binding).