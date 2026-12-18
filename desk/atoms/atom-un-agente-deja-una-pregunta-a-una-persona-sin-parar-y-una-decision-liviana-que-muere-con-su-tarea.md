---
sldb:
  by: agent
  at: '2026-12-18T02:57:49Z'
  authority: generated
  via: create_document
id: atom-un-agente-deja-una-pregunta-a-una-persona-sin-parar-y-una-decision-liviana-que-muere-con-su-tarea
title: Un agente deja una pregunta a una persona sin parar y una decisión liviana
  que muere con su tarea
five_wh_one_plus: how
tags: []
pointers: []
---

# Un agente deja una pregunta a una persona sin parar y una decisión liviana que muere con su tarea

## Answer

deskops ask deja un QuestionDoc en desk/questions ligado a una tarea; el agente sigue trabajando. deskops answer lo responde y copia la respuesta a las referencias de la tarea; cuando la tarea avanza, sus preguntas respondidas se borran con retire_document (las abiertas quedan). deskops decide deja un LightDecisionDoc en desk/decisions; al cerrar la tarea se borra, y si es durable antes se guarda como átomo (five_wh_one_plus why). Código: deskops/operations/hitl.py.
