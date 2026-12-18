---
sldb:
  by: agent
  at: '2026-12-18T00:27:39Z'
  authority: generated
  via: save_document_payload
id: task-r8-corte-a-deskops2-aceptacion-en-verde-renombre-migrate-md-y-borrar-el-paquete-viejo
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 6f23b622f
- tests/aceptacion_impl
- MIGRATE.md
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

Dentro: el corte en la rama (pasos de Implementation Path), MIGRATE.md y la retirada del átomo de build_neighbours. desk install y doctor ya existen en deskops2: no se reescriben. Mientras sldb docs retire no esté en main de sldb, los borrados siguen usando desk/retirements.jsonl como hoy; el cambio a docs retire es una tarea aparte cuando llegue. Fuera: migrar los repos consumidores (cada uno con MIGRATE.md). Línea base de sldb stores check en main al 17-12: 1 líneas ERROR/FAIL; el corte no puede subir ese número. tests/deskops no existe hoy: tests/deskops2 se renombra sin fusionar. Orden: primero el commit del corte, después deskops atoms delete --ref <sha de ese commit> en otro commit. La tarea se cierra cuando la rama cumple Done When y la integración a main está hecha; la integración espera a R6.

## Implementation Path

_Outline the expected implementation route or affected surface._

Repo /home/jp/proyectos/SLDB_1/deskops, worktree ../deskops-wt-r8, rama r8-corte-v2 (apilada sobre r6-viewdoc). 1) git rm -r deskops/ (el paquete viejo entero). 2) git mv deskops2 deskops y reemplazar 'deskops2' por 'deskops' en imports, cadenas de módulo (python -m deskops2), data/ y docs dentro del paquete. 3) Tests: quedan tests/aceptacion_impl (sin el interruptor DESKOPS_IMPL: siempre corre el paquete nuevo; se borran los skipif de IMPL), tests/deskops2 se renombra a tests/deskops, y tests/fixtures; se borran tests/acceptance, arquitectura, core, e2e_agent, operations, ops, runtime, surfaces, graph_oracle_v1 y los helpers de la raíz de tests/ que solo usan esos. 4) pyproject.toml: deskops = 'deskops.surfaces.cli:main', plugin sldb 'deskops.models.registry:PLUGIN', package-data de deskops = el de deskops2, sin la sección deskops2. 5) .sldb/store.yaml de deskops: refs deskops.core.models: y deskops2.models: pasan a deskops.models:; sldb stores build y sldb stores check. 6) data/desk_declaration.yaml deja de sembrar desk/lifecycle/*legacy-resolved*.md. 7) MIGRATE.md: partir de git show eabc428c6:MIGRATE.md y corregir solo lo que difiere hoy (número de modelos: 25 con CommentDoc; módulo del MCP según exista en deskops/surfaces). 8) Commit del corte. 9) deskops atoms delete atom-build-neighbours-de-absolute-paths-resuelve-el-registro-con-resolve-registered-root --ref <sha del paso 8> --reason ..., en otro commit. 10) Integración a main, solo con R6 ya en main: pausa de main por mensaje a las sesiones, push, una nota por repo del registro con deskops message send apuntando a MIGRATE.md.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests
- ruff check deskops
- sldb stores check --store .sldb

## Done When

_Name the observable condition that makes the task complete._

En la rama: no existe deskops2/ ni el paquete viejo; python -m pytest -q -n 2 tests pasa entero; ruff check deskops pasa; deskops --help y deskops view board --root . corren; sldb stores check --store .sldb no tiene errores que no estuvieran en main; MIGRATE.md existe.
