---
sldb:
  by: agent
  at: '2026-12-17T23:43:24Z'
  authority: generated
  via: create_document
id: task-el-cierre-de-una-tarea-con-spec-id-en-references-avisa-al-inbox-de-specir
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
from_drawer: desk/drawer/plans/aviso-a-specir-al-cerrar/README.md
---

# El cierre de una tarea con spec:<id> en references avisa al inbox de specIR

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

closeout commit y closeout resolved-by, después de crear el commit de cierre, mandan una nota al inbox de specIR cuando la tarea tiene referencias spec:<id>: título 'implementa: <ids>', cuerpo con la tarea, el sha y la lista. Sin spec:<id> no se manda nada. Si el envío falla, el cierre no se deshace y la salida dice que el aviso falló.

## Scope

_State what is in scope and what is out of scope._

deskops2/operations/closeout.py (después de _commit) y deskops2/operations/mensajes.py (message_send). spec:<id> no rompe sldb stores check ni closeout verify. Fuera: escribir en kimun; hooks declarados (C6).

## Implementation Path

_Outline the expected implementation route or affected surface._

Repo /home/jp/proyectos/SLDB_1/deskops. En closeout.py, una función _avisar_spec(root, task_id, refs, sha) que filtra refs con prefijo 'spec:' y llama a message_send(body, title=f'implementa: {ids}', kind='suggestion', to='specir', root=root); la llaman closeout_commit y closeout_resolved_by tras el commit, y su resultado va en la salida como 'spec_notice'. Test nuevo tests/aceptacion_impl/test_aviso_spec_al_cerrar.py con dos desks (el destino registrado como specir): test_cierre_con_spec_avisa y test_cierre_sin_spec_no_avisa.

## Validation

_List the checks required before this task can close._

- DESKOPS_IMPL=nuevo python -m pytest -q tests/aceptacion_impl/test_aviso_spec_al_cerrar.py

## Done When

_Name the observable condition that makes the task complete._

Los dos tests pasan con DESKOPS_IMPL=nuevo y una tarea con spec:x en references pasa sldb stores check sin referencia rota.
