---
sldb:
  by: agent
  at: '2026-12-18T00:31:57Z'
  authority: generated
  via: save_document_payload
id: task-deskops2-lee-y-escribe-direcciones-canonicas-de-sldb-ad08-para-que-sldb-pueda-integrar-ad09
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

deskops/ (el paquete, desde R8): documents.resolve y read aceptan una dirección canónica st/<Modelo>/<nombre> además de las formas actuales; una función documents.address(modelo, nombre) arma la dirección con format_address(Address(model=..., document=...)) de sldb.api, y todo lugar que hoy arma 'Modelo:nombre' con f-string la usa (unos 40 en operations/, documents.py y models/task_lifecycle.py); los rsplit(':') que sacan el nombre de una referencia pasan a parse_address. Los sujetos de anclaje doc:<Modelo>:<nombre> cambian solo si sldb confirma que AD09 los retira. No toca desk/spec (entity) hasta que specIR lo diga, ni source_id/target_id de los RelationDoc (los reescribe sldb edges canonicalize). Hoy deskops no lee export_id en ningún lado.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests
- ruff check deskops

## Done When

_Name the observable condition that makes the task complete._

grep -rnE "f\"[A-Z][A-Za-z]+Doc:\\{|\\{row\\['model'\\]\\}:\\{" deskops da cero; python -m pytest -q -n 2 tests pasa entero; se avisa a sldb y specIR para cerrar junto con la migración de specIR.
