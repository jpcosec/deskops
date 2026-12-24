---
sldb:
  by: agent
  at: '2026-12-24T16:36:39Z'
  authority: generated
  via: create_document
id: task-enrutado-a-catalogo-de-modelos-desde-openrouter-y-pi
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
- deskops/enrutado/catalogo.py
- tests/enrutado/test_catalogo.py
- tests/fixtures/enrutado/openrouter-models.json
- tests/fixtures/enrutado/pi-list-models.txt
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms:
- atom-workflow-role-model-routing
---

# Enrutado A: catálogo de modelos desde OpenRouter y el inventario de pi

## Rationale

_Explain why this task exists or the business driver behind it._

Pieza A del plan desk/drawer/plans/enrutado-de-modelos/README.md (pedido de JP 2026-12-24): la decisión de modelo por rol necesita precio y fuerza de cada modelo y la lista de modelos que pi puede correr.

## Goal

_Describe the concrete result this task must produce._

Existe deskops/enrutado/catalogo.py con cargar_catalogo, ModeloOR, CatalogoNoDisponible, inventario_pi, listar_pi y mapear, tal como los define la sección "Pieza A — catálogo" del plan, con tests sobre los fixtures reales.

## Scope

_State what is in scope and what is out of scope._

Entra: el paquete deskops/enrutado/ (crear deskops/enrutado/__init__.py vacío si no existe), el módulo catalogo.py, la copia de los fixtures desk/drawer/plans/enrutado-de-modelos/fixtures/openrouter-models.json y pi-list-models.txt a tests/fixtures/enrutado/ (bytes idénticos), y tests/enrutado/test_catalogo.py. Sale: cuota, Jev, la decisión, la CLI, review y dispatch (son las tareas B, C y D). No se agregan dependencias a pyproject.toml: HTTP con urllib.request de la biblioteca estándar.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) Leer la sección "Pieza A — catálogo" del plan; es el contrato exacto (nombres, firmas, orden de mapear, ruta del caché). 2) Escribir catalogo.py: cargar_catalogo descarga con urllib (inyectable: un parámetro opcional `abrir` con la firma de urllib.request.urlopen para que el test no use red), escribe y reusa <cache_dir>/openrouter-models.json según max_age_h, usa el caché viejo sin red marcando viejo=True, y lanza CatalogoNoDisponible sin red ni caché. 3) inventario_pi parsea el texto de pi --list-models saltando el encabezado; listar_pi corre `pi --list-models` con subprocess.run(timeout=60). 4) mapear con el orden alias → openrouter → vendor + normalización '-' entre dígitos a '.' → None. 5) Tests con los fixtures copiados: el catálogo parsea los 10 modelos reales; anthropic/claude-sonnet-5.6 trae coding_agent_index 57; los :free salen gratis=True; inventario_pi del texto real devuelve pares (provider, model) sin el encabezado e incluye ("anthropic", "claude-opus-5-6"); mapear("anthropic", "claude-sonnet-5-6") da "anthropic/claude-sonnet-5.6"; mapear("deepseek","deepseek-flash") da None sin alias y el id del alias con alias; el caché se reusa sin llamar a `abrir` y sin red ni caché se lanza CatalogoNoDisponible. Los valores esperados salen de leer el fixture en el test, no de literales copiados a mano, salvo los ids de ejemplo citados aquí.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/enrutado/test_catalogo.py
- ruff check deskops/enrutado tests/enrutado

## Done When

_Name the observable condition that makes the task complete._

python -m pytest -q tests/enrutado/test_catalogo.py pasa y ruff no reporta errores en deskops/enrutado.
