---
subject: model <= DomainEntityDoc
where: ''
condition: 'any(rel:has_attribute: model <= EntityAttributeDoc)'
severity: alert
moment: on_check
message: The domain entity has no attribute; nothing says what it carries.
---

# A domain entity has attributes