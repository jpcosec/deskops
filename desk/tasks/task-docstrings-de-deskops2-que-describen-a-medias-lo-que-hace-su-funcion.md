---
sldb:
  by: agent
  at: '2026-12-17T19:58:04Z'
  authority: generated
  via: save_document_payload
id: task-docstrings-de-deskops2-que-describen-a-medias-lo-que-hace-su-funcion
status: active
summary: ''
tags: []
current_node: ritual-testing
history:
- task_hands_to_testing
references: []
depends_on: []
pills: []
files: []
pointers: []
task_type: task.docs
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/conocimiento-a-specir/docstrings-deskops2.md
---

# Docstrings de deskops2 que describen a medias lo que hace su función

## Rationale

_Explain why this task exists or the business driver behind it._

specIR no muda al spec lo que el código ya dice. 19 átomos se implementan en funciones de deskops2 cuyo docstring lo dice a medias o no lo dice; completarlos permite que esos átomos no se muden.

## Goal

_Describe the concrete result this task must produce._

Las funciones de deskops2 listadas en desk/drawer/plans/conocimiento-a-specir/docstrings-deskops2.md tienen un docstring que describe completo lo que la función hace hoy, en inglés como el resto del código.

## Scope

_State what is in scope and what is out of scope._

Dentro: solo docstrings (de función o de módulo) de las funciones de esa lista, en deskops2/. Fuera: cambiar cualquier línea que no sea docstring; describir conducta que la función no tiene aunque el átomo la mencione; tocar átomos, deskops/ (el paquete viejo) o tests.

## Implementation Path

_Outline the expected implementation route or affected surface._

El archivo desk/drawer/plans/conocimiento-a-specir/docstrings-deskops2.md tiene 19 entradas, una por línea con guion: el id del átomo, una flecha, la ruta y función de deskops2 (ruta relativa a deskops2/) y entre paréntesis qué le falta al docstring. Una entrada puede nombrar dos funciones; se completan las dos. La entrada de operations/interface.py es el docstring del módulo; es el único docstring de módulo que se toca. Para cada entrada: 1. Abrir la función. 2. Leer su cuerpo y las funciones que llama directamente (un nivel). 3. Reescribir el docstring: primera línea, resumen corto; después, qué recibe, qué devuelve, qué escribe o commitea y qué errores lanza, solo si el cuerpo lo hace. Lo que la entrada marca como faltante entra solo si el cuerpo lo hace; si no, no se menciona. Inglés, sin nombrar el átomo. 4. Comprobar contra origin/main: git diff --stat origin/main muestra solo archivos de deskops2/ y git diff -U0 origin/main solo cambia líneas dentro de docstrings.

## Validation

_List the checks required before this task can close._

- ruff check deskops2
- PYTHONPATH=. python -c 'import deskops2.operations, deskops2.surfaces.cli, deskops2.surfaces.mcp'

## Done When

_Name the observable condition that makes the task complete._

Las 19 funciones de la lista tienen docstring nuevo, el diff solo toca docstrings y los dos comandos de Validation pasan.
