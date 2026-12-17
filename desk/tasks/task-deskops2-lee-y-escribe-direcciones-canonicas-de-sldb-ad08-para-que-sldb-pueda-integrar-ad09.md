---
sldb:
  by: agent
  at: '2026-12-17T22:41:57Z'
  authority: generated
  via: create_document
id: task-deskops2-lee-y-escribe-direcciones-canonicas-de-sldb-ad08-para-que-sldb-pueda-integrar-ad09
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-r8-corte-a-deskops2-aceptacion-en-verde-renombre-migrate-md-y-borrar-el-paquete-viejo
pills: []
files: []
pointers: []
task_type: task.refactor
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/direccion-canonica-ad08/README.md
---

# deskops2 lee y escribe direcciones canónicas de sldb (AD08) para que sldb pueda integrar AD09

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

deskops2 deja de armar y partir direcciones de la forma vieja Modelo:nombre y usa format_address, parse_address y resolve_address de sldb.api. Hoy deskops no lee export_id en ningún lado (grep: cero lecturas en deskops2, ui y tests); lo que falta es la forma de las direcciones.

## Scope

_State what is in scope and what is out of scope._

deskops2/: los f-strings Modelo:{nombre} (despacho, flow, atomos, comentarios) y los rsplit(':') que sacan el nombre de una dirección (task_lifecycle, flujo, _vistas_forma). No toca desk/spec (entity) hasta que specIR lo diga, ni source_id/target_id de los RelationDoc (los reescribe sldb edges canonicalize). Va después de R8: el paquete viejo deskops/ ya no existe.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- DESKOPS_IMPL=nuevo python -m pytest -q -n 2 tests/aceptacion_impl

## Done When

_Name the observable condition that makes the task complete._

grep de f-strings Doc:{ y de rsplit(':') sobre direcciones en deskops2 da cero; la suite de aceptación con DESKOPS_IMPL=nuevo pasa; se avisa a sldb y specIR para cerrar junto con la migración de specIR.
