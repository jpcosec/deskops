---
sldb:
  by: agent
  at: '2026-12-18T04:08:19Z'
  authority: generated
  via: save_document_payload
id: task-c7-hooks-al-crear-cambiar-y-borrar-eventos-de-anclaje-oyente-y-jev
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- a759b60ff
- 5ea7be8a2
- tests/aceptacion_impl/test_hooks.py
- desk/atoms/atom-deskops-listen-corre-los-hooks-que-disparan-las-escrituras-del-store.md
depends_on:
- task-c4-modelos-en-tres-clases-tipos-declarados-y-borrado-declarado
pills: []
files:
- deskops/operations/comentarios.py
- deskops/operations/interface.py
- deskops/operations/_comun.py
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

`deskops listen` corre los hooks que disparan las escrituras del store. Los de documento los declara cada modelo en __hooks__ = [{name, on, when, run}] (mecanismo de sldb main: on es create, update, delete o move; when un predicado sobre el payload; sldb.api.hooks_due dice qué dispara y no corre nada). Los de ancla (sldb publica sldb.anchor.<estado> cuando el código anclado cambia: intact, changed, lost) los declara el desk en desk/config.json como anchor_hooks = [{name, states, run}]. listen corre cada run como comando (sin shell), guarda el cursor y sigue.

## Scope

_State what is in scope and what is out of scope._

Dentro: deskops listen con --once (procesa lo pendiente y sale) y modo continuo con --interval; el cursor en .sldb/runtime/deskops-listen.cursor (no va a git); la primera vez arranca desde el presente salvo --from-start; cada run se parte con shlex y corre con las variables DESKOPS_HOOK, DESKOPS_SUBJECT, DESKOPS_MODEL, DESKOPS_NAME, DESKOPS_EVENT; anchor_hooks con {anchor} y {state} en run; la salida lista cada disparo con su código de salida, y un hook que falla no frena a los demás. Fuera: hooks por desk para tipos de documento (llegan con los tipos declarados de C4b), Jev (un hook puede llamar cualquier comando, también un juicio de Jev; integrarlo es otra tarea), los hooks viejos de las aristas del ciclo de vida.

## Implementation Path

_Outline the expected implementation route or affected surface._

["Operaci\u00f3n listen en deskops/operations/oyente.py sobre sldb.api.hooks_due y sldb.api.events", "anchor_hooks le\u00eddos de desk/config.json", "Tests de aceptaci\u00f3n con un modelo de prueba que declara __hooks__, registrado en el store temporal"]

## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests/aceptacion_impl/test_hooks.py
- ruff check deskops tests

## Done When

_Name the observable condition that makes the task complete._

["tests/aceptacion_impl/test_hooks.py comprueba por el CLI: crear un documento de un modelo con un hook on create y correr deskops listen --once corre ese hook", "un update que cumple el when corre su hook y uno que no lo cumple no", "un cambio de estado de ancla corre el anchor_hook declarado para ese estado", "un segundo deskops listen --once sin escrituras nuevas no corre nada"]
