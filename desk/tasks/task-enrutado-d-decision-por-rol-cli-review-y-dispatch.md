---
sldb:
  by: agent
  at: '2026-12-24T16:36:44Z'
  authority: generated
  via: create_document
id: task-enrutado-d-decision-por-rol-cli-review-y-dispatch
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references:
- desk/drawer/plans/enrutado-de-modelos/README.md
depends_on:
- task-enrutado-a-catalogo-de-modelos-desde-openrouter-y-pi
- task-enrutado-b-cuota-y-bloqueos-por-cuenta
- task-enrutado-c-juicio-de-jev-sobre-la-tarea
pills: []
files:
- deskops/enrutado/decision.py
- deskops/operations/enrutado.py
- deskops/operations/interface.py
- deskops/operations/review.py
- deskops/operations/despacho.py
- desk/config.json
- desk/atoms/atom-workflow-role-model-routing.md
- tests/enrutado/test_decision.py
- tests/enrutado/test_cableado.py
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms:
- atom-workflow-role-model-routing
- atom-jev-filtra-y-propone-en-deskops-no-reemplaza-las-compuertas-ni-decide-por-jp
---

# Enrutado D: decisión de modelo por rol, comandos route y cableado en review y dispatch

## Rationale

_Explain why this task exists or the business driver behind it._

Pieza D del plan desk/drawer/plans/enrutado-de-modelos/README.md (pedido de JP 2026-12-24): junta catálogo, cuota y juicio en una decisión por rol y la usa al revisar y al despachar.

## Goal

_Describe the concrete result this task must produce._

deskops/enrutado/decision.py elige provider y modelo por rol según la sección "Pieza D" del plan; `deskops route explain` y `deskops route accounts` la muestran; review preflight/bundle y dispatch prepare la usan cuando routing.enabled es true; el átomo atom-workflow-role-model-routing describe la regla nueva.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/enrutado/decision.py; un módulo de operaciones deskops/operations/enrutado.py con route_explain y route_accounts (decorados con _operation, cli=("route","explain") y ("route","accounts"), solo lectura) importados en deskops/operations/interface.py como las demás familias; el cambio en deskops/operations/review.py (_write_attempt y la elección de engine) y en deskops/operations/despacho.py (dispatch_prepare); la sección routing en desk/config.json con enabled true y los valores por defecto del plan; reescribir el cuerpo y el Answer de desk/atoms/atom-workflow-role-model-routing.md con la regla nueva; tests en tests/enrutado/test_decision.py y tests/enrutado/test_cableado.py. Sale: cambiar catalogo.py, cuota.py o juicio.py más allá de lo que la decisión necesite importar.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) Leer "Pieza D" del plan: reglas de revisor (hacia abajo), executor y tester (hacia arriba, umbrales [0, 40, 49, 55], gratis_sin_benchmark_arriba false), exclusión de vendor del tester, orden por clase, uso y precio, y la forma de Decision. 2) elegir recibe catálogo, estado de cuentas, inventario y juicio ya calculados (inyectables) además de una función de conveniencia que los arma desde la config; los tests usan los fixtures reales de tests/fixtures/enrutado/ para armarlos. 3) review: sin --engine y con routing.enabled, tomar el argv del perfil runtime-pi-deepseek-flash, reemplazar el valor después de --provider y de --model por los de la decisión del revisor, guardar profile "routed:<provider>/<model>", model y selection_reason=motivo en manifest.json y la Decision en routing.json del intento; con --engine explícito o routing deshabilitado, comportamiento idéntico al de hoy. 4) dispatch_prepare: con routing.enabled, request["model"] = Decision; para tester, excluir_vendor sale del request.json del run del executor de la misma tarea si existe. 5) Tests: revisor elige un gratis antes que cualquier plan; executor con dificultad 3 no elige un modelo con fuerza < 55 si hay uno ≥ 55; executor con dificultad 1 prefiere un plan con menor uso; un provider bloqueado nunca sale elegido; tester no repite el vendor del executor; sin candidatos sobre el umbral elige el más fuerte con motivo "ninguno alcanza el umbral"; review con routing deshabilitado deja el manifest igual que hoy; dispatch prepare con routing escribe request.json con model.provider y model.model. El revisor real no se lanza en los tests: el argv se verifica reemplazando la función que corre el proceso.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/enrutado
- python -m pytest -q -n 4 tests/aceptacion_impl tests/deskops
- ruff check deskops tests/enrutado
- deskops route explain executor --task task-enrutado-d-decision-por-rol-cli-review-y-dispatch
- deskops route accounts

## Done When

_Name the observable condition that makes the task complete._

tests/enrutado pasa, la suite de aceptacion_impl y deskops sigue verde, y los dos comandos route corren sobre este desk y muestran una decisión con motivo.
