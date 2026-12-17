---
sldb:
  by: agent
  at: '2026-12-17T23:29:50Z'
  authority: generated
  via: save_document_payload
id: task-r8-corte-a-deskops2-aceptacion-en-verde-renombre-migrate-md-y-borrar-el-paquete-viejo
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-r1-suite-de-aceptacion-de-deskops-independiente-de-la-implementacion
- task-r4-operaciones-del-flujo-en-deskops2-crear-editar-avanzar-revisar-y-cerrar
- task-r5-conocimiento-y-comunicacion-en-deskops2-atomos-dominios-cajon-inbox-mensajes-y-registro
- task-r6-vistas-de-deskops2-como-viewdoc-de-sldb
- task-r7-deskops2-delega-el-despacho-de-agentes-a-scion-y-paseo
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/reescritura-deskops/README.md
---

# R8 Corte a deskops2: aceptación en verde, renombre, MIGRATE.md y borrar el paquete viejo

## Rationale

_Explain why this task exists or the business driver behind it._

La reescritura termina cuando el paquete nuevo reemplaza al viejo sin romper a los repos que lo usan.

## Goal

_Describe the concrete result this task must produce._

La suite de aceptación pasa entera con DESKOPS_IMPL=nuevo, deskops2 pasa a llamarse deskops, el paquete viejo y sus tests se borran, y MIGRATE.md dice a cada repo consumidor qué cambia.

## Scope

_State what is in scope and what is out of scope._

Dentro: el corte, MIGRATE.md, avisos a las sesiones y repos consumidores, y las operaciones de mantenimiento que ninguna otra tarea tiene y la aceptación pide: desk install (instalar skill y MCP en un repo) y doctor (salud del desk). Fuera: migrar los repos consumidores (lo hace cada uno con MIGRATE.md). Al borrar el paquete viejo se retira también atom-build-neighbours-de-absolute-paths-resuelve-el-registro-con-resolve-registered-root (decisión de JP del 17-12: deskops2 no tiene build_neighbours).
Además: message ack, atoms delete y los cierres usan sldb docs retire (sldb.api.retire_document, con razón y control de referencias) en vez de escribir desk/retirements.jsonl, una vez que sldb lo integre a main.

## Implementation Path

_Outline the expected implementation route or affected surface._

Pedir pausa de main a las otras sesiones, renombrar, correr la suite completa, push, avisar por desk inbox a cada repo del registro.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests
- find deskops -name '*.py' | xargs cat | wc -l

## Done When

_Name the observable condition that makes the task complete._

DESKOPS_IMPL=nuevo pasa tests/aceptacion_impl entera; find deskops -name '*.py' | xargs cat | wc -l da 7.000 o menos; MIGRATE.md existe y los consumidores recibieron la nota.
