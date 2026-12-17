---
sldb:
  by: agent
  at: '2026-12-17T14:56:37Z'
  authority: generated
  via: save_document_payload
id: task-c8-la-ui-arma-sus-pantallas-desde-los-tipos-declarados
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

# C8: la UI arma sus pantallas desde los tipos declarados

## Rationale

_Explain why this task exists or the business driver behind it._

Con los tipos de documento declarados como datos (tarea C4), la UI no debería necesitar código por tipo: hoy cada pantalla y formulario está escrito a mano.

## Goal

_Describe the concrete result this task must produce._

La UI (carpeta ui/ del repo deskops, React con componentes del sistema de diseño Astryx) muestra tarjeta, detalle y formulario de cualquier tipo declarado a partir de su esquema, que el servidor deskops/surfaces/http.py sirve en /api/schema/<tipo>.

## Scope

_State what is in scope and what is out of scope._

Dentro: un cambio único en ui/ para reemplazar las pantallas por tipo con componentes genéricos que leen el esquema, y la ruta /api/schema en el servidor. Después de este cambio, agregar un tipo nuevo no requiere tocar ui/. Fuera: el diseño visual.

## Implementation Path

_Outline the expected implementation route or affected surface._

["Ruta /api/schema/<tipo> en deskops/surfaces/http.py", "Componentes genéricos de tarjeta, detalle y formulario en ui/", "Test con un tipo declarado solo en la fixture"]

## Validation

_List the checks required before this task can close._

- cd ui && npm test
- python -m pytest -q tests/aceptacion/test_http_schema.py

## Done When

_Name the observable condition that makes the task complete._

Un test de ui/ declara en su fixture un tipo de tarea que no existe en el código y comprueba que el Board muestra su tarjeta y la pantalla Tarea su formulario, sin componentes específicos de ese tipo.
