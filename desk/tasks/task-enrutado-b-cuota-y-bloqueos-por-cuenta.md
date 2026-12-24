---
sldb:
  by: agent
  at: '2026-12-24T16:36:41Z'
  authority: generated
  via: create_document
id: task-enrutado-b-cuota-y-bloqueos-por-cuenta
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references:
- desk/drawer/plans/enrutado-de-modelos/README.md
depends_on: []
pills: []
files:
- deskops/enrutado/__init__.py
- deskops/enrutado/cuota.py
- tests/enrutado/test_cuota.py
- tests/fixtures/enrutado/pi-auth-check.jsonl
- tests/fixtures/enrutado/pi-session-errors.jsonl
- tests/fixtures/enrutado/codex-rate-limits.jsonl
- tests/fixtures/enrutado/openrouter-key.json
- tests/fixtures/enrutado/deepseek-balance.json
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms:
- atom-workflow-role-model-routing
---

# Enrutado B: clase de cobro, bloqueos y uso por cuenta

## Rationale

_Explain why this task exists or the business driver behind it._

Pieza B del plan desk/drawer/plans/enrutado-de-modelos/README.md (pedido de JP 2026-12-24): las suscripciones se usan según se vayan gastando, así que hay que saber qué cuenta tiene cuota y cuál no.

## Goal

_Describe the concrete result this task must produce._

Existe deskops/enrutado/cuota.py con la clase de cobro, los bloqueos de las cinco fuentes, el uso por provider y estado(), tal como los define la sección "Pieza B — cuota" del plan, con tests sobre los fixtures reales.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/enrutado/cuota.py (crear deskops/enrutado/__init__.py vacío si no existe), la copia de los fixtures pi-auth-check.jsonl, pi-session-errors.jsonl, codex-rate-limits.jsonl, openrouter-key.json y deepseek-balance.json desde desk/drawer/plans/enrutado-de-modelos/fixtures/ a tests/fixtures/enrutado/ (bytes idénticos), y tests/enrutado/test_cuota.py. Sale: catálogo, Jev, decisión, CLI, review, dispatch. No importa catalogo.py (lo hace otra tarea en paralelo): la clase gratis por precio 0 la recibe estado() como un conjunto de ids gratis ya calculado por quien llama. Sin dependencias nuevas.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) Leer "Pieza B — cuota" del plan: es el contrato (clases, Bloqueo, cinco fuentes, textos que bloquean y que no, alcance, hasta, levantamiento por éxito posterior, lectura de keys). 2) Cada fuente es una función que recibe sus entradas inyectables (ruta de sesiones, ruta de codex, función de HTTP, función que corre pi auth check, `ahora`) para que los tests usen los fixtures y un `ahora` fijo, sin red ni HOME real. 3) Las keys: entorno, luego ~/.pi/agent/secrets.env; nunca se loguean. 4) Tests: con pi-auth-check.jsonl, google-gemini-cli queda bloqueado y anthropic no, y anthropic es plan y deepseek api; con deepseek-balance.json deepseek queda bloqueado con hasta=None; con openrouter-key.json no hay bloqueo openrouter:pago y el uso es spend_usd/limit_usd del archivo; con pi-session-errors.jsonl y un `ahora` justo después del último error de cada tipo: el error "402 Insufficient Balance" de deepseek bloquea deepseek con hasta=None, el "reset after 17h14m7s" de google-gemini-cli bloquea hasta momento + 17h14m7s, el "Try again in ~40 min" de openai-codex bloquea hasta momento + 40 min, "No capacity available for model gemini-2.5-pro" bloquea solo google-gemini-cli/gemini-2.5-pro, y "Request timed out." no bloquea; un éxito posterior del mismo alcance levanta el bloqueo; codex-rate-limits.jsonl da el uso de openai-codex = used_percent/100. Para el éxito posterior el test arma una línea de sesión copiando una línea real del fixture y cambiando solo stopReason y timestamp.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/enrutado/test_cuota.py
- ruff check deskops/enrutado tests/enrutado

## Done When

_Name the observable condition that makes the task complete._

python -m pytest -q tests/enrutado/test_cuota.py pasa y ruff no reporta errores en deskops/enrutado.
