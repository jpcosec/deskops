---
sldb:
  by: agent
  at: '2026-12-24T16:36:42Z'
  authority: generated
  via: create_document
id: task-enrutado-c-juicio-de-jev-sobre-la-tarea
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references:
- desk/drawer/plans/enrutado-de-modelos/README.md
- https://docs.typesafe.ai/api.md
depends_on: []
pills: []
files:
- deskops/enrutado/__init__.py
- deskops/enrutado/juicio.py
- tests/enrutado/test_juicio.py
- tests/fixtures/enrutado/jev-response.json
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms:
- atom-jev-filtra-y-propone-en-deskops-no-reemplaza-las-compuertas-ni-decide-por-jp
---

# Enrutado C: juicio de Jev sobre la dificultad y el tipo de la tarea

## Rationale

_Explain why this task exists or the business driver behind it._

Pieza C del plan desk/drawer/plans/enrutado-de-modelos/README.md (pedido de JP 2026-12-24): la tarea (dificultad y qué se pide) es un criterio de la decisión y lo juzga Jev, no un LLM.

## Goal

_Describe the concrete result this task must produce._

Existe deskops/enrutado/juicio.py con juzgar_tarea y Juicio, tal como los define la sección "Pieza C — juicio de Jev" del plan, con caché y con el camino sin Jev explícito.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/enrutado/juicio.py (crear deskops/enrutado/__init__.py vacío si no existe), la copia del fixture desk/drawer/plans/enrutado-de-modelos/fixtures/jev-response.json a tests/fixtures/enrutado/jev-response.json (bytes idénticos) y tests/enrutado/test_juicio.py. Sale: catálogo, cuota, decisión, CLI, review, dispatch. Sin dependencias nuevas (urllib).

## Implementation Path

_Outline the expected implementation route or affected surface._

1) Leer "Pieza C — juicio de Jev" del plan: endpoint, modelo jev-latest, state, las dos preguntas con sus criterios textuales, Juicio, caché por SHA-256 del state y camino sin-jev con routing.dificultad_por_defecto (por defecto 2). 2) La función HTTP es inyectable (parámetro opcional `enviar` que recibe el cuerpo JSON y devuelve el dict de respuesta) para que los tests no usen red; la key: TYPESAFE_API_KEY del entorno, luego ~/.pi/agent/secrets.env. 3) Tests: el cuerpo armado tiene model jev-latest, el state con los 7 campos de la tarea y las preguntas dificultad (score, 4 criterios en orden) y tipo (choice); con jev-response.json como respuesta (el fixture real tiene preguntas `difficulty` y `kind`; el test renombra esas claves a `dificultad` y `tipo` sobre el dict leído del archivo, sin tocar valores) el Juicio sale con dificultad 0, fuente "jev" y modelo_jev "jev-1.14.0"; la segunda llamada con el mismo state lee el caché sin llamar a `enviar`; sin key o con `enviar` que lanza error sale fuente "sin-jev", dificultad 2 y el motivo nombra la causa. 4) Una prueba de humo real, marcada para saltarse si no hay TYPESAFE_API_KEY, llama a Jev con una tarea pequeña y verifica solo la forma del Juicio.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/enrutado/test_juicio.py
- ruff check deskops/enrutado tests/enrutado

## Done When

_Name the observable condition that makes the task complete._

python -m pytest -q tests/enrutado/test_juicio.py pasa y ruff no reporta errores en deskops/enrutado.
