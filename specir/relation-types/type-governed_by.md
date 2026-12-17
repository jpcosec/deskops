---
name: governed_by
direction: directed
cardinality: many_to_many
axis: WHY
source_types:
- DomainOperationDoc
- ApiOperationDoc
- InterfaceActionDoc
target_types:
- PolicyDoc
condition: ''
---

# Governed by

## Description

The operation or action may run only as the policy allows; an access level is such a policy.