---
subject: model <= InterfaceControlDoc
where: ''
condition: 'any(rel:belongs_to: model <= InterfaceScreenDoc or model <= InterfaceInstanceDoc)'
severity: alert
moment: on_check
message: The interface control belongs to no screen.
---

# An interface control belongs to a screen