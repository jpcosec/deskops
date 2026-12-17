---
sldb:
  by: agent
  at: '2026-12-17T18:55:20Z'
  authority: authored
  via: create_document
origen: declarado
verificacion: sin_verificar
verificado_por: ''
evidencia: ''
desconocidos: {}
entity: DomainEntityDoc:entity-taskdoc
---

# ritual-testing

## Description

Nodo del ciclo de vida de una tarea. Transiciones: ritual-testing → ritual-execution (task_returns_to_execution); ritual-testing → ritual-closeout (task_hands_to_closeout). Desde cualquiera → closed por superseded o resolved-by.
