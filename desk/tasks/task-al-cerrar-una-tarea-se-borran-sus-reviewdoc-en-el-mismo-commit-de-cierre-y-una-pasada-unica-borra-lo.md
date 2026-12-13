---
sldb:
  by: agent
  at: '2026-12-13T03:28:42Z'
  authority: generated
  via: create_document
id: task-al-cerrar-una-tarea-se-borran-sus-reviewdoc-en-el-mismo-commit-de-cierre-y-una-pasada-unica-borra-lo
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
---

# Al cerrar una tarea se borran sus ReviewDoc en el mismo commit de cierre, y una pasada única borra los de tareas ya cerradas

## Rationale

_Explain why this task exists or the business driver behind it._

Decisión de JP (2026-12-13): los recibos de una tarea cerrada se borran apenas cierra; git los conserva en el commit de cierre. Hoy quedan en desk/reviews con su subject apuntando a una tarea que ya no existe (unos 1000 en este desk).

## Goal

_Describe the concrete result this task must produce._

closeout (commit, resolved-by, supersede, retire) borra del desk y del store los ReviewDoc cuyo subject es la tarea que cierra, en el mismo commit de cierre, después de que la regla de cierre los leyó; y una pasada única (comando existente o deskops desk update --apply) borra los ReviewDoc cuyo subject ya no existe.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/services/closure.py y la pasada de limpieza, con sldb.api para quitar los documentos (nunca rm a mano), tests sintéticos y el CHANGELOG. Sale: borrar recibos de tareas abiertas, y los registros que no son ReviewDoc.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- Test sintético: cerrar una tarea con recibos los borra en el commit de cierre y el store queda sin aristas colgantes
- Test sintético: la pasada única borra los recibos de una tarea ya cerrada y deja los de una abierta
- Probado en una copia del desk real: board y doctor sin errores nuevos

## Done When

_Name the observable condition that makes the task complete._
