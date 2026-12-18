---
sldb:
  by: agent
  at: '2026-12-18T05:26:10Z'
  authority: generated
  via: save_document_payload
id: task-c8-la-ui-arma-sus-pantallas-desde-los-tipos-declarados
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 625dc6748
- tests/aceptacion_impl/test_esquema.py
- ui/tests/esquema.test.ts
- desk/atoms/atom-un-tipo-de-tarea-es-un-modelo-declarado-que-el-desk-genera-no-una-clase-de-deskops.md
depends_on:
- task-c4-modelos-en-tres-clases-tipos-declarados-y-borrado-declarado
pills: []
files:
- deskops/operations/esquema.py
- deskops/operations/interface.py
- ui/src/api.ts
- ui/src/screens/Tarea.tsx
- ui/tests/esquema.test.ts
- tests/aceptacion_impl/test_esquema.py
- tests/deskops/test_superficies.py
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

La pantalla Tarea de la UI (carpeta ui/, React con Astryx) muestra y deja editar los campos propios del tipo de la tarea (los que su modelo agrega sobre TaskDoc) leyendo el esquema del tipo, que el servidor da en /api/schema. Así un tipo declarado nuevo (por ejemplo task.ui con un campo screen) se ve y se edita sin tocar ui/.

## Scope

_State what is in scope and what is out of scope._

Dentro: una operación schema(task_type) en deskops/operations con cli ('schema',) y superficie MCP, que el servidor HTTP expone sola como GET /api/schema?task_type=<tipo> (las rutas salen de las operaciones, deskops/surfaces/http.py build_routes); devuelve los campos que el modelo del tipo agrega sobre TaskDoc, cada uno con nombre, tipo, descripción, valores permitidos (enum) y por omisión. En ui/: un componente genérico en la pantalla Tarea que pide ese esquema y muestra cada campo con su valor y un editor que guarda con la operación edit task ya existente. Fuera: el diseño visual, el Board (ya muestra el tipo como texto) y los formularios de creación.

## Implementation Path

_Outline the expected implementation route or affected surface._

["Operaci\u00f3n schema en deskops/operations/esquema.py, registrada en interface.py", "Componente CamposDelTipo en ui/src/screens/Tarea.tsx que lee /api/schema", "Test de aceptaci\u00f3n Python de /api/schema con task.ui declarado en el desk de prueba", "Test de ui/ con un esquema de fixture de un tipo que no existe en el c\u00f3digo"]

## Validation

_List the checks required before this task can close._

- cd ui && npm test
- python -m pytest -q tests/aceptacion_impl/test_esquema.py

## Done When

_Name the observable condition that makes the task complete._

["GET /api/schema?task_type=task.ui en un desk con task.ui declarado devuelve el campo screen", "ui/tests/esquema.test.ts, con un esquema de fixture de un tipo inexistente en el c\u00f3digo, comprueba que sus campos propios salen en la lista que la pantalla Tarea muestra, sin c\u00f3digo espec\u00edfico del tipo"]
