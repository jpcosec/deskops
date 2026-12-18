---
sldb:
  by: agent
  at: '2026-12-18T12:46:07Z'
  authority: generated
  via: create_document
id: task-closeout-verify-avisa-cuando-una-corrida-de-la-tarea-pasa-su-presupuesto-de-tiempo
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
from_drawer: desk/drawer/tasks/task-presupuesto-de-tiempo-el-closeout-registra-cuanto-tardo-la-validacion-y-avisa-sobre-n-minutos.md@85acbcbba264a2b5dd9322f3edcd49dfd2eb0ce0
---

# closeout verify avisa cuando una corrida de la tarea pasa su presupuesto de tiempo

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Con time_budget_minutes en desk/config.json (o config.local.json), closeout verify agrega una alerta por cada RunDoc de la tarea cuya duración (ended_at - started_at) pasa ese presupuesto: 'run <id>: <M> min, presupuesto <N> min'. Si el result.json del run_dir trae validation_seconds, la alerta dice además qué parte fue validación ('<V> min en validación, <P> %'). Sin la clave, o sin corridas terminadas, no hay alerta. Nunca bloquea el cierre. Pedido de antonia-lab (16-12): las micro pasaban 60-80 % del tiempo en pruebas pesadas.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/operations/closeout.py (alertas de verify), la clave en docs/configuration.md y un test. No entra: cambiar RunDoc ni que deskops corra la validación.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) leer RunDoc de la tarea (runs_list). 2) duración y validation_seconds del result.json. 3) alerta si pasa time_budget_minutes. 4) test con un RunDoc falso.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_presupuesto_tiempo.py

## Done When

_Name the observable condition that makes the task complete._

Con time_budget_minutes: 10 y una corrida de 25 min con validation_seconds 1200, verify trae una alerta con 25 min, 20 min en validación y 80 %; sin la clave, ninguna.
