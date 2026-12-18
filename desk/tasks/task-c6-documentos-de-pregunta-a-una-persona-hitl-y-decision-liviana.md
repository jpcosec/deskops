---
sldb:
  by: agent
  at: '2026-12-18T02:57:06Z'
  authority: generated
  via: save_document_payload
id: task-c6-documentos-de-pregunta-a-una-persona-hitl-y-decision-liviana
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references: []
depends_on:
- task-c4-modelos-en-tres-clases-tipos-declarados-y-borrado-declarado
pills: []
files:
- deskops/models/comment.py
- deskops/operations/comentarios.py
- deskops/operations/flow.py
- deskops/operations/closeout.py
- deskops/models/registry.py
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/cambio-del-repo/README.md
---

# C6: documentos de pregunta a una persona (HITL) y decisión liviana

## Rationale

_Explain why this task exists or the business driver behind it._

Regla de JP (2026-12-16): faltan dos documentos de ejecución. La pregunta a una persona (HITL), para que un agente pueda esperar una respuesta humana sin parar el trabajo, y la decisión liviana, un ADR chico que no va al spec.

## Goal

_Describe the concrete result this task must produce._

Dos tipos de documento de ejecución nuevos con su CLI. QuestionDoc: pregunta, quién pregunta, a quién, tarea asociada, opciones, respuesta, quién respondió, cuándo; estado open o answered. LightDecisionDoc: decisión, contexto, alternativas, quién decidió, durable sí/no.

## Scope

_State what is in scope and what is out of scope._

Dentro: dos modelos de clase execution en deskops/models, como clases Python igual que CommentDoc (los tipos declarados sin Python llegan con C4b, que los convertirá); los comandos `deskops ask` (crea una pregunta ligada a una tarea), `deskops answer <id> --answer <texto>` (la responde, guarda quién y cuándo, y agrega a las referencias de la tarea una línea 'respuesta: <id>: <texto>') y `deskops decide` (crea una decisión ligada a una tarea). Fin de vida: al avanzar una tarea, deskops borra con sldb.api.retire_document sus preguntas respondidas; al cerrar una tarea, borra sus decisiones, y antes, para cada decisión durable, crea un átomo (deskops add atom, five_wh_one_plus why) con la decisión y su contexto. Una pregunta abierta no se borra. Fuera: UI (C8).

## Implementation Path

_Outline the expected implementation route or affected surface._

["QuestionDoc y LightDecisionDoc en deskops/models, registrados en MODEL_REFS y en una carpeta desk/questions y desk/decisions", "Operaciones ask, answer y decide en deskops/operations", "Borrado de preguntas respondidas en advance_task y de decisiones en el cierre (commit y resolved-by), con \u00e1tomo previo si es durable", "Tests de aceptaci\u00f3n por el CLI"]

## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests/aceptacion_impl/test_hitl.py
- ruff check deskops tests

## Done When

_Name the observable condition that makes the task complete._

["tests/aceptacion_impl/test_hitl.py comprueba por el CLI: una pregunta se crea, se responde, su respuesta queda en las referencias de la tarea y la pregunta se borra cuando la tarea avanza", "una pregunta abierta sigue ah\u00ed despu\u00e9s de avanzar la tarea", "una decisi\u00f3n durable crea su \u00e1tomo y se borra al cerrar su tarea; una no durable se borra sin \u00e1tomo"]
