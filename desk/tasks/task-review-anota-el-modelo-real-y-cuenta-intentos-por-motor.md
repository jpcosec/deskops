---
sldb:
  by: agent
  at: '2026-12-17T18:36:37Z'
  authority: generated
  via: save_document_payload
id: task-review-anota-el-modelo-real-y-cuenta-intentos-por-motor
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references:
- desk/inbox/20261217-152959-alert-review-el-manifest-anota-el-modelo-equivocado-y-el-tope-ignora-el-motor.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# review anota el modelo real y cuenta intentos por motor

## Rationale

_Explain why this task exists or the business driver behind it._

Con --engine runtime-pi-qwen36-local el manifest.json dice model: deepseek/deepseek-flash, así que el recibo no dice qué modelo revisó; y el tope de intentos y el 'unchanged' no miran el motor, así que revisar el mismo texto con otro modelo exige --force.

## Goal

_Describe the concrete result this task must produce._

En deskops/core/review.py: (1) en la rama no-claude de _command (la que hoy pone model: MODEL; un motor es claude cuando _is_claude(engine) da True, ya existe), model sale del argv: si trae --model, es el valor de --model, con el de --provider delante y una barra si --provider existe (ej. local/qwen36); si no trae --model, la constante MODEL tal cual, aunque haya --provider. (2) _next_attempt_dir recibe el engine_id y cuenta intentos y detecta 'unchanged' solo entre intentos del mismo motor. El motor de un intento es el campo profile de su manifest.json (ya se escribe hoy, línea ~769, con el engine_id); un intento sin manifest.json o sin profile cuenta como del motor runtime-pi-deepseek-flash.

## Scope

_State what is in scope and what is out of scope._

Dentro: deskops/core/review.py y un test nuevo tests/surfaces/test_review_engine.py. Fuera: deskops2 (su review no acepta --engine; eso va al corte R8), el formato de los recibos ReviewDoc, cambiar flags del CLI.

## Implementation Path

_Outline the expected implementation route or affected surface._

1. Leer _command, _flag_value, _next_attempt_dir y _run_one en deskops/core/review.py. 2. Cambiar la rama no-claude de _command según el Goal (1). 3. Pasar engine_id de _run_one a _next_attempt_dir y filtrar attempts y prior por el profile de cada manifest.json, según el Goal (2). 4. Test nuevo tests/surfaces/test_review_engine.py con un runner falso (copiar cómo tests/surfaces/test_review_command.py inyecta el runner), con max_attempts=1 en los casos (b) y (c): (a) motor pi con extra_args --provider local --model qwen36 deja model 'local/qwen36' en manifest.json; (b) el mismo texto revisado con motor A y después con motor B, sin --force, corre la segunda revisión (no da unchanged ni error de tope); (c) el mismo texto y el mismo motor dos veces da unchanged la segunda vez.

## Validation

_List the checks required before this task can close._

- SLDB_NO_RESIDENT=1 python -m pytest -q tests/surfaces/test_review_engine.py tests/surfaces/test_review_command.py

## Done When

_Name the observable condition that makes the task complete._

Los tres casos del test pasan y tests/surfaces/test_review_command.py sigue pasando.
