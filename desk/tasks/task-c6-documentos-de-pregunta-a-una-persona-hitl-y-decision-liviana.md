---
sldb:
  by: agent
  at: '2026-12-17T14:56:18Z'
  authority: generated
  via: save_document_payload
id: task-c6-documentos-de-pregunta-a-una-persona-hitl-y-decision-liviana
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-c4-modelos-en-tres-clases-tipos-declarados-y-borrado-declarado
pills: []
files: []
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

Dentro: los dos modelos declarados como tipos (mecanismo de la tarea C4), y los comandos `deskops ask` (crea una pregunta), `deskops answer <id>` (la responde y anota la respuesta en las referencias de la tarea) y `deskops decide` (crea una decisión). Fin de vida: una pregunta respondida se borra cuando su tarea avanza; una decisión se borra al cerrar su tarea, y si es durable, antes se crea un átomo con su contenido. Fuera: UI (C8).

## Implementation Path

_Outline the expected implementation route or affected surface._

["Declarar QuestionDoc y LightDecisionDoc", "Comandos ask, answer y decide", "Borrado al avanzar o cerrar la tarea; átomo para la decisión durable", "Tests de aceptación"]

## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests/aceptacion/test_hitl.py

## Done When

_Name the observable condition that makes the task complete._

tests/aceptacion/test_hitl.py comprueba por el CLI: una pregunta se crea, se responde, su respuesta queda en la tarea y se borra al avanzar; una decisión durable crea su átomo y se borra al cerrar su tarea.
