---
sldb:
  by: agent
  at: '2026-12-25T07:20:08Z'
  authority: generated
  via: save_document_payload
id: task-closeout-commit-se-niega-con-preguntas-abiertas
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- 'task_returns_to_execution: avance prematuro: falta implementar'
- task_hands_to_testing
- task_hands_to_closeout
references:
- desk/inbox/20261225-023714-suggestion-huecos-de-deskops-para-el-flujo-polylith-antonia-lab-desde-el-acta-25.md
- d18b5447627141dc8f6f65fa0c2ea67d0979f21e
- tests/deskops/test_cierre_con_preguntas.py
- desk/atoms/atom-closeout-commit-se-niega-mientras-la-tarea-tenga-una-pregunta-abierta.md
depends_on: []
pills: []
files:
- deskops/operations/closeout.py
- tests/deskops/test_cierre_con_preguntas.py
- docs/workflow-policy-reference.md
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-closeout-commit-se-niega-con-preguntas-abiertas.md@7732a53b70c3f4a14fc867caf8e055be266c70b7
---

# closeout commit se niega con preguntas abiertas

## Rationale

_Explain why this task exists or the business driver behind it._

Huecos 1 y 2 (entrega retenida con preguntas). deskops ask ya deja la pregunta ligada a la tarea, pero closeout commit cierra y borra la tarea con la pregunta sin responder, y queda huérfana. El patrón dice que quien implementa puede preguntar y dejar la parte pendiente.

## Goal

_Describe the concrete result this task must produce._

deskops closeout commit falla si existe un QuestionDoc con task igual al id de la tarea y status "open" (deskops answer lo pasa a answered). El OperationError nombra cada pregunta por id y título y su fix es deskops answer <id> --text "<respuesta>". La comprobación corre antes de cualquier escritura o commit (antes de _record_task).

## Scope

_State what is in scope and what is out of scope._

Entra: closeout_commit en deskops/operations/closeout.py, como código Python (la pregunta apunta a la tarea, no al revés, y la tarea no la referencia); y en docs/workflow-policy-reference.md, bajo "Closeout rules", una frase que lo diga. Sale: closeout verify (no cambia), supersede, resolved-by, retire, advance, que no se frena.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/operations/closeout.py (closeout_commit), leyendo QuestionDoc con status open de la tarea.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops/test_cierre_con_preguntas.py

## Done When

_Name the observable condition that makes the task complete._

El archivo de pruebas nuevo, en un desk temporal con una tarea lista para cerrar y deskops ask: closeout commit sale con código distinto de 0, nombra la pregunta, no crea commit (git rev-parse HEAD igual) y la tarea sigue en desk/tasks; tras deskops answer el cierre crea el commit.
