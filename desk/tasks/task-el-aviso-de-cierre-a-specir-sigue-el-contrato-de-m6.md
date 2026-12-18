---
sldb:
  by: agent
  at: '2026-12-18T12:27:32Z'
  authority: generated
  via: create_document
id: task-el-aviso-de-cierre-a-specir-sigue-el-contrato-de-m6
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

# El aviso de cierre a specIR sigue el contrato de M6

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Cuando closeout cierra una tarea con referencias spec:<id>, la nota a specIR tiene título 'cerrada: <task-id>', kind suggestion y cuerpo YAML con task, commit (sha del cierre), tests (referencias de la tarea que son archivos de test), materializations (referencias en desk/materializations) e implements (ids sin el prefijo spec:). Un spec: vacío o con espacios hace fallar closeout verify antes de cerrar. Contrato propuesto por specIR para su M6 y aceptado.

## Scope

_State what is in scope and what is out of scope._

Entra: _avisar_spec y la comprobación de referencias spec: en deskops/operations/closeout.py, y tests/aceptacion_impl/test_aviso_spec_al_cerrar.py. No entra: lo que specIR hace al recibir la nota.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) cuerpo YAML con las cinco claves desde las referencias. 2) título cerrada: <id>. 3) verify rechaza spec: inválido. 4) extender el test de aceptación existente.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/aceptacion_impl/test_aviso_spec_al_cerrar.py

## Done When

_Name the observable condition that makes the task complete._

Cerrar una tarea con spec:x manda una nota con el título y las cinco claves, y una referencia 'spec:con espacio' hace fallar verify.
