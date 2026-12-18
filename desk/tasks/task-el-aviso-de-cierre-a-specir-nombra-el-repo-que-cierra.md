---
sldb:
  by: agent
  at: '2026-12-18T12:41:28Z'
  authority: generated
  via: save_document_payload
id: task-el-aviso-de-cierre-a-specir-nombra-el-repo-que-cierra
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 5399fe4f3
- tests/aceptacion_impl/test_aviso_spec_al_cerrar.py
- desk/atoms/atom-cerrar-una-tarea-con-spec-avisa-a-specir-con-un-cuerpo-yaml-fijo.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# El aviso de cierre a specIR nombra el repo que cierra

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Si el repo que cierra no es specIR, el aviso de M6 manda commit: repo-<name>:<sha> y cada test o materialización como repo-<name>:<ruta>; un test de un tercer repo conserva su repo con el prefijo repo-. <name> es el id con que el registro de specIR (desk/registry) registra el checkout que cierra; si no está, el project_identity del que cierra. Si cierra specIR, todo va tal cual. Pedido de specIR: un sha suelto lo buscaría en su propio checkout.

## Scope

_State what is in scope and what is out of scope._

Entra: _avisar_spec y helpers en deskops/operations/closeout.py y tests/aceptacion_impl/test_aviso_spec_al_cerrar.py.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) _name_in_target busca en el registro de specIR la entrada cuyo checkout es éste. 2) _notice_refs califica commit, tests y materializations. 3) test con repo-<identidad>:<sha>.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/aceptacion_impl/test_aviso_spec_al_cerrar.py

## Done When

_Name the observable condition that makes the task complete._

El aviso de un repo que no es specIR trae commit: repo-<name>:<sha>, y graph_ui sale como graph-ui.
