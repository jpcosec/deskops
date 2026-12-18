---
sldb:
  by: agent
  at: '2026-12-18T01:35:40Z'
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
files:
- deskops/documents.py
- deskops/operations/_vistas_forma.py
- deskops/operations/flujo.py
- deskops/operations/atomos.py
- deskops/operations/review.py
- deskops/models/task_lifecycle.py
- deskops/data/views/task.md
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

El paquete deskops (este repo; antes se llamaba deskops2) deja de armar y partir direcciones de documentos a mano: las escribe en la forma canónica de sldb st/<Modelo>/<nombre> y las lee con sldb.api.normalize_address, que acepta la forma vieja y la canónica y devuelve un Address con .model y .document. Las anclas pasan de doc:<Modelo>:<nombre> a doc:st/<Modelo>/<nombre> (sldb main 335cb816f ya las acepta). Así sldb puede integrar AD09, que vuelve error la forma vieja (eso lo hace sldb, no esta tarea).

## Scope

_State what is in scope and what is out of scope._

1) deskops/documents.py: resolve y read aceptan st/<Modelo>/<nombre> además de <Modelo>:<nombre>; un selector sin ':' ni '/' (nombre suelto o prefijo) sigue resolviéndose como hoy. Las direcciones se leen con sldb.api.normalize_address. 2) Nueva función documents.address(modelo, nombre) -> str = sldb.api.format_address(sldb.api.Address(model=modelo, document=nombre)), que emite st/<Modelo>/<nombre>. 3) Todo sitio que arma una dirección o un sujeto de ancla con f-string pasa a documents.address (anclas: 'doc:' + documents.address(...)). Son los que lista grep -rnE 'f"(doc:)?\{[^}]+\}:\{|f"(doc:)?[A-Z][A-Za-z]*Doc:\{' deskops --include=*.py (46 líneas el 17-12, 6 de ellas anclas doc:). 4) Todo sitio que parte un export_id, source_id o target_id con rsplit(':') o partition(':') para sacar modelo o nombre pasa a normalize_address; el ejecutor los encuentra con grep -rn "rsplit(\":\"\|partition(\":\")" deskops. Los split(':') de tags (namespace:valor) y de punteros code: no se tocan. 5) El needle de la vista task (deskops/data/views/task.md) busca las anclas en la forma nueva.

## Implementation Path

_Outline the expected implementation route or affected surface._

Orden: (a) documents.address y la lectura canónica en resolve/read, con su test; (b) reemplazo de los sitios del punto 3, módulo por módulo; (c) parseos del punto 4; (d) needle de la vista task; (e) suite completa. Sin alias propio de deskops: la forma vieja se sigue leyendo porque normalize_address la acepta.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests
- ruff check deskops

## Done When

_Name the observable condition that makes the task complete._

["grep -rnE 'f\"(doc:)?\\{[^}]+\\}:\\{|f\"(doc:)?[A-Z][A-Za-z]*Doc:\\{' deskops --include=*.py devuelve 0 líneas", "documents.read(root, \"st/RitualDoc/ritual-testing\") devuelve el mismo documento que \"RitualDoc:ritual-testing\" (test nuevo)", "Un recibo de review nuevo tiene subject doc:st/<Modelo>/<nombre> y la vista task lo muestra (test)", "python -m pytest -q -n 2 tests en verde y ruff check deskops limpio", "Al cerrar, el agente que cierra escribe a sldb y a specIR con deskops message send que deskops ya escribe direcciones canónicas, nombrando el commit con que la tarea entró a main"]
