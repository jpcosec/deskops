---
sldb:
  by: agent
  at: '2026-12-16T00:51:41Z'
  authority: generated
  via: create_document
id: task-r1-suite-de-aceptacion-de-deskops-independiente-de-la-implementacion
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
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/reescritura-deskops/README.md
---

# R1 Suite de aceptación de deskops independiente de la implementación

## Rationale

_Explain why this task exists or the business driver behind it._

La reescritura necesita una red que pruebe comportamiento y no partes internas, y que corra igual contra el paquete viejo y el nuevo.

## Goal

_Describe the concrete result this task must produce._

Una suite en tests/aceptacion_impl/ que prueba deskops solo por su CLI (salida, desk, git) y elige la implementación con DESKOPS_IMPL=viejo|nuevo; con el paquete viejo pasa entera.

## Scope

_State what is in scope and what is out of scope._

Dentro: portar los ~60 archivos de test que hoy prueban por el CLI sin importar internos, más un test por CLI para cada comportamiento de docs/reconstruccion/ que hoy solo cubre un test interno. Fuera: despacho, reap, integrate, runtime y cola (salen de deskops); tests de partes internas; migraciones y legado.

## Implementation Path

_Outline the expected implementation route or affected surface._

Inventariar tests/ por import (los que no importan deskops.core/ops/runtime/operations); un fixture que corre el CLI elegido por DESKOPS_IMPL en un desk temporal; mover o reescribir; tabla de cobertura contra las secciones de docs/reconstruccion/ en el README de la suite.

## Validation

_List the checks required before this task can close._

- DESKOPS_IMPL=viejo python -m pytest -q -n 2 tests/aceptacion_impl
- grep -rLE '^from deskops|^import deskops' tests/aceptacion_impl/test_*.py

## Done When

_Name the observable condition that makes the task complete._

DESKOPS_IMPL=viejo pytest tests/aceptacion_impl pasa; cada sección de modelo.md, ciclo-de-vida.md y operaciones.md (salvo despacho) tiene al menos un test listado en la tabla de cobertura; ningún archivo de la suite importa deskops.* salvo el fixture.
