---
sldb:
  by: agent
  at: '2026-12-18T05:25:58Z'
  authority: generated
  via: save_document_payload
id: task-c4b-los-tipos-de-tarea-son-modelos-declarados-que-heredan-de-taskdoc
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 625dc6748
- 975eba78b
- tests/aceptacion_impl/test_tipos_declarados.py
- desk/atoms/atom-un-tipo-de-tarea-es-un-modelo-declarado-que-el-desk-genera-no-una-clase-de-deskops.md
depends_on: []
pills: []
files:
- deskops/models/task_types.py
- deskops/models/registry.py
- deskops/data/task_types.yaml
- deskops/documents.py
- deskops/desk.py
- deskops/operations/flow.py
- deskops/operations/interface.py
- deskops/operations/review.py
- deskops/operations/poda.py
- deskops/operations/mantenimiento.py
- tests/aceptacion_impl/test_tipos_declarados.py
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/cambio-del-repo/README.md
---

# C4b: los tipos de tarea son modelos declarados que heredan de TaskDoc

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Los siete tipos de tarea (task.code, task.docs, task.debug, task.refactor, task.decision, task.external, task.aggregate) dejan de ser clases Python en deskops/models/task_types.py y pasan a ser declaraciones de modelo con base TaskDoc, de modo que un desk agregue un tipo nuevo (por ejemplo una tarea de UI con campos extra) declarándolo, sin escribir Python.

## Scope

_State what is in scope and what is out of scope._

Dentro: los siete tipos pasan de clases Python (deskops/models/task_types.py) a declared_models de sldb. La fuente es un solo archivo de datos, deskops/data/task_types.yaml, que registry.package_declaration lee. La jerarquía es la de hoy: seis tipos heredan de TaskDoc y task.refactor hereda de TaskCodeDoc. deskops busca un modelo por nombre en deskops.models y, si no está, en el store (sldb.api.load_registered_model). La lista de tipos de tarea (hoy TASK_TYPE_MODELS en task_types.py) sale de los modelos registrados en el store que heredan de TaskDoc; así aparece solo un tipo que un desk declara con sldb.api.create_model (base TaskDoc). Las reglas deskops/data/rules/rule-activation-task-*.md y rule-closeout-task-*.md no cambian: su subject nombra el modelo por nombre (model <= TaskCodeDoc), y el nombre se mantiene. Fuera: hooks por tipo (C7), la UI (C8). Requiere el arreglo de sldb de la rama declared-models-inherited-defaults; hasta que entre a main, se prueba con una copia de esa rama en PYTHONPATH.

## Implementation Path

_Outline the expected implementation route or affected surface._

["deskops/data/task_types.yaml con los siete tipos y registry.package_declaration con declared_models", "documents.model_type(root, nombre): deskops.models y si no el store", "task_types(root): tipo -> modelo, desde los modelos registrados que heredan de TaskDoc; reemplaza TASK_TYPE_MODELS", "Reemplazar getattr(models, ...) por model_type en documents, desk, flow, review, poda y mantenimiento", "Test: declarar task.ui con un campo screen y crear una tarea de ese tipo con deskops add task --task-type task.ui"]

## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests
- ruff check deskops tests

## Done When

_Name the observable condition that makes the task complete._

["deskops/models no define clases por tipo de tarea", "sldb models list --store .sldb (desde la ra\u00edz de deskops) muestra los siete tipos", "tests/aceptacion_impl/test_tipos_declarados.py declara task.ui (base TaskDoc, campo screen) con sldb.api.create_model y crea una tarea de ese tipo con deskops add task --task-type task.ui"]
