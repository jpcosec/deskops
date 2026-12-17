---
sldb:
  by: agent
  at: '2026-12-17T14:56:27Z'
  authority: generated
  via: save_document_payload
id: task-c7-hooks-al-crear-cambiar-y-borrar-eventos-de-anclaje-oyente-y-jev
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

# C7: hooks al crear, cambiar y borrar; eventos de anclaje; oyente y Jev

## Rationale

_Explain why this task exists or the business driver behind it._

Reglas de JP (2026-12-16): declarar un tipo de documento declara sus hooks (al crear, al cambiar de estado, al borrar), y el anclaje al código detecta mutaciones: cuando el código anclado cambia, eso dispara hooks.

## Goal

_Describe the concrete result this task must produce._

Cada tipo declarado puede listar comandos on_create, on_state y on_delete; `deskops listen` escucha los eventos de escritura de sldb y corre esos comandos; un ancla que cambia de estado (intact, changed, lost son los estados de ancla de sldb) es un evento más.

## Scope

_State what is in scope and what is out of scope._

Dentro: el campo de hooks en la declaración del tipo, el comando deskops listen y sus tests. Jev es un modelo de juicio tipado de TypeSafe: se usa solo en hooks que necesitan decidir algo no determinista (por ejemplo, si una nota del inbox es un bug); el resto de los hooks son comandos. Precondición: sldb publica eventos de escritura (`sldb --help` lista un comando de eventos); si no, bloqueada por la nota 'Seis capacidades que deskops necesita de sldb' en el inbox de sldb.

## Implementation Path

_Outline the expected implementation route or affected surface._

["Verificar la precondición en sldb", "Campo hooks en la declaración de tipo", "deskops listen consume eventos y ejecuta hooks", "Evento de cambio de ancla", "Tests de aceptación"]

## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests/aceptacion/test_hooks.py

## Done When

_Name the observable condition that makes the task complete._

tests/aceptacion/test_hooks.py comprueba: crear una nota de inbox corre su on_create; avanzar una tarea corre su on_state; modificar un archivo anclado corre el hook de cambio de ancla; todo sin llamar deskops advance.
