---
sldb:
  by: agent
  at: '2026-12-18T08:15:48Z'
  authority: generated
  via: create_document
id: task-los-ejemplos-ejecutables-del-manual-de-operacion-vuelven-a-correr-en-una-prueba
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on: []
pills: []
files: []
pointers: []
task_type: task.docs
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Los ejemplos ejecutables del manual de operación vuelven a correr en una prueba

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

tests/deskops/test_manual_ejecutable.py extrae los bloques 'bash runnable' de docs/operator-manual.md en orden y los corre en un repo de prueba con HOME propio y un deskops que apunta a este checkout; falla con el número de bloque, el comando y su salida. Los bloques que hoy no corren se arreglan con la superficie actual o se borran. Es el test que R8 borró (tests/arquitectura/test_operator_manual.py en 6f23b622f^), adaptado.

## Scope

_State what is in scope and what is out of scope._

Entra: el test nuevo y docs/operator-manual.md. No entra: cambiar comandos del CLI, otros documentos.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) copiar el test de 6f23b622f^:tests/arquitectura/test_operator_manual.py a tests/deskops/test_manual_ejecutable.py, con SLDB_NO_RESIDENT=1 en el entorno. 2) correrlo y arreglar el manual bloque por bloque hasta que pase. 3) correr la Validation.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_manual_ejecutable.py

## Done When

_Name the observable condition that makes the task complete._

El test nuevo pasa.
