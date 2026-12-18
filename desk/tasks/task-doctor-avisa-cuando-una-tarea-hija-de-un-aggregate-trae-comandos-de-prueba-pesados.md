---
sldb:
  by: agent
  at: '2026-12-18T06:14:36Z'
  authority: generated
  via: save_document_payload
id: task-doctor-avisa-cuando-una-tarea-hija-de-un-aggregate-trae-comandos-de-prueba-pesados
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- f08145485
- tests/deskops/test_validacion_pesada.py
- desk/atoms/atom-el-criterio-de-un-aggregate-no-se-copia-a-sus-hijas-y-doctor-avisa-si-pasa.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/tasks/task-validacion-por-nivel-una-tarea-hija-valida-con-test-targeted-y-se-avisa-de-los-comandos-pesados.md
---

# doctor avisa cuando una tarea hija de un aggregate trae comandos de prueba pesados

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

deskops doctor agrega una alerta por cada tarea que hereda (inherits_from) de una task.aggregate y tiene en su validation un comando que contiene alguno de los patrones pesados. Los patrones salen de desk/config.json, clave heavy_validation (lista de textos); si la clave no está, se usan: playwright, e2e, screenshot, captura, make check, mutmut, benchmark. La comparación es por subcadena sin distinguir mayúsculas. La alerta nombra la tarea y el comando.

## Scope

_State what is in scope and what is out of scope._

Entra: el chequeo de salud _inherited_criteria_check de deskops/operations/mantenimiento.py (o uno nuevo junto a él) y un test nuevo. No entra: add task (no avisa en esta tarea), deskops test targeted ni integrate (no existen), tareas sin aggregate.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) tests/deskops/test_validacion_pesada.py con el fixture de tests/deskops/test_criterio_heredado.py: un aggregate task-macro y dos hijas con inherits_from ['task-macro'], una con validation ['npx playwright test'] y otra con ['npm test -- pantalla']; el chequeo alerta la primera y no la segunda; con desk/config.json {"heavy_validation": ["pantalla"]} alerta la segunda y no la primera. 2) implementar. 3) correr la Validation.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_validacion_pesada.py

## Done When

_Name the observable condition that makes the task complete._

El test nuevo pasa.
