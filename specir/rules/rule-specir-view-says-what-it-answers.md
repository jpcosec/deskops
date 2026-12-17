---
subject: model <= InterfaceViewDoc
where: ''
condition: has(question) and has(main_action)
severity: alert
moment: on_check
message: The view declares no question or no main action.
---

# A view says what question it answers and its main action