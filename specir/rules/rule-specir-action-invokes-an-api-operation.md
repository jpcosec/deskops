---
subject: model <= InterfaceActionDoc
where: ''
condition: 'any(rel:invokes: model <= ApiOperationDoc) or any(rel:navigates_to: model
  <= InterfaceScreenDoc or model <= InterfaceStateDoc) or any(rel:owned_by: model
  <= PieceDoc)'
severity: error
moment: on_check
message: An interface action invokes no API operation, navigates nowhere and names
  no piece that has to provide it.
---

# An interface action invokes an operation of the API