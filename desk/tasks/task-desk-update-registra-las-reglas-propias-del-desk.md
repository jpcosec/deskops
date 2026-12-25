---
sldb:
  by: agent
  at: '2026-12-25T07:17:44Z'
  authority: generated
  via: save_document_payload
id: task-desk-update-registra-las-reglas-propias-del-desk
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
- 18e6abe8ccd9cae57418893c2d4a0032f60ca846
- tests/deskops/test_reglas_propias_del_desk.py
- desk/atoms/atom-desk-update-registra-las-reglas-propias-del-desk-y-doctor-avisa-las-que-faltan.md
depends_on: []
pills: []
files:
- deskops/operations/mantenimiento.py
- tests/deskops/test_reglas_propias_del_desk.py
- docs/workflow-policy-reference.md
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-desk-update-registra-las-reglas-propias-del-desk.md@7732a53b70c3f4a14fc867caf8e055be266c70b7
---

# desk update registra las reglas propias del desk

## Rationale

_Explain why this task exists or the business driver behind it._

Hueco 3 (marca de diseño como condición de activación). Ya se expresa con un RuleDoc del desk que pide un recibo owner (deskops review record --kind owner). Pero el archivo desk/lifecycle/rule-activation-*.md propio queda sin registrar: desk update --apply no lo toma (la doc dice que sí), advance no lo evalúa y doctor dice que todo está sano. La puerta queda abierta en silencio.

## Goal

_Describe the concrete result this task must produce._

Una regla propia del desk es un archivo desk/lifecycle/rule-*.md sin fila en sldb.api.indexed_documents con su ruta. deskops desk update (sin --apply) lista cada una en divergences; con --apply la registra como RuleDoc con sldb.api.track_document_file (name = nombre del archivo sin .md), sin tocar su contenido, y la nombra en repaired. deskops doctor emite una alert (no error) por cada una, con la ruta y el comando deskops desk update --apply.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/operations/mantenimiento.py; y en docs/workflow-policy-reference.md (a) un apartado corto "Marca de diseño aprobado" y (b) corregir la frase "`reproduction`, `goldens` and `owner` have no command yet": los tres tienen deskops review record --kind. La marca de diseño es solo esto: un recibo de kind owner sobre la tarea, exigido por una RuleDoc propia del desk. La receta: archivo desk/lifecycle/rule-activation-design-approved.md con subject "model <= TaskCodeDoc", where current_node = "ritual-execution", condition any(^subject: anchor_state = "intact" and verdict = "accepted" and kind = "owner"), severity error, moment on_transition y un message; luego deskops desk update --apply; quien diseña corre deskops review record --kind owner <task> y deskops review dispose <review-id> --verdict accepted --reason <por qué>. La receta dice también que el recibo se ancla al contrato de la tarea, no a archivos de declaración. Sale: desk/models, atar la marca a una declaración, bloquear ediciones, reglas fuera de desk/lifecycle.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/operations/mantenimiento.py (desk_update, doctor), solo a través de sldb.api.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops/test_reglas_propias_del_desk.py

## Done When

_Name the observable condition that makes the task complete._

El archivo de pruebas nuevo, en un desk temporal creado con deskops init: escribe la regla de la receta; desk update la lista en divergences y doctor la alerta; tras desk update --apply, deskops advance task de una task.code falla nombrando rules/rule-activation-design-approved; tras record y dispose accepted del recibo owner ese nombre ya no aparece en el fallo; un segundo --apply no cambia nada y doctor no alerta.
