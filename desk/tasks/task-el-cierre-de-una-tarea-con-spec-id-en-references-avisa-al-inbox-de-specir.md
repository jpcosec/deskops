---
sldb:
  by: agent
  at: '2026-12-17T23:46:33Z'
  authority: generated
  via: save_document_payload
id: task-el-cierre-de-una-tarea-con-spec-id-en-references-avisa-al-inbox-de-specir
status: active
summary: ''
tags: []
current_node: ritual-testing
history:
- task_hands_to_testing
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

Repo /home/jp/proyectos/SLDB_1/deskops. En deskops2/operations/closeout.py, función _avisar_spec(root: Path, task_id: str, refs: list[str], sha: str) -> dict | None: ids = los refs que empiezan con 'spec:' sin el prefijo; si no hay, devuelve None. Si hay, llama message_send(body, title='implementa: ' + ', '.join(ids), kind='suggestion', to='specir', root=str(root)) con body = 'Tarea: <task_id>\nCommit: <sha>\nElementos: <ids separados por coma>'. Devuelve {'ok': True, 'ids': ids, 'path': <path de la nota>} o, si message_send lanza cualquier excepción, {'ok': False, 'ids': ids, 'error': str(exc)} sin relanzar. closeout_commit y closeout_resolved_by la llaman justo después de obtener el sha de su commit de cierre (la variable que hoy devuelven como 'commit'), con las references de la tarea leídas antes de borrarla, y agregan 'spec_notice' a su dict de salida. spec:<id> no se resuelve contra nada: es externa; si sldb stores check la reporta como rota, se ajusta cómo deskops2 declara references (no se crea el elemento). Test nuevo tests/aceptacion_impl/test_aviso_spec_al_cerrar.py: test_cierre_con_spec_avisa (dos desks; el destino se registra con 'repo register specir <ruta>' en el desk origen; la nota aparece en el inbox destino con título 'implementa: x') y test_cierre_sin_spec_no_avisa (spec_notice es None y el inbox destino queda vacío).

## Validation

_List the checks required before this task can close._

- DESKOPS_IMPL=nuevo python -m pytest -q tests/aceptacion_impl/test_aviso_spec_al_cerrar.py

## Done When

_Name the observable condition that makes the task complete._

Los dos tests pasan con DESKOPS_IMPL=nuevo y una tarea con spec:x en references pasa sldb stores check sin referencia rota.
