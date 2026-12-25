---
sldb:
  by: agent
  at: '2026-12-24T19:30:00Z'
  authority: generated
  via: create_document
id: task-enrutado-detecta-un-oauth-de-pi-invalido-aunque-auth-check-no-refresh-diga-ready
status: deferred
summary: ''
tags: []
current_node: ''
history: []
references:
- desk/drawer/plans/enrutado-de-modelos/README.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms:
- atom-workflow-role-model-routing
---

# Enrutado: detecta un OAuth de pi inválido aunque auth check --no-refresh diga ready

## Rationale

_Explain why this task exists or the business driver behind it._

Hallado al cerrar las tareas de enrutado (2026-12-24): con el refresh token de openai-codex inválido (invalid_state), `pi auth check --provider openai-codex --json --no-refresh` responde ready, y el router puede elegir un provider muerto. Sin --no-refresh sí responde invalid, pero refresca y puede competir con otros procesos (así se rompió el token).

## Goal

_Describe the concrete result this task must produce._

deskops/enrutado/cuota.py bloquea un provider OAuth cuyo token no se puede usar, sin provocar refrescos concurrentes.

## Scope

_State what is in scope and what is out of scope._

Entra: la fuente pi-auth de cuota.py y sus tests. Sale: el resto del enrutado.

## Implementation Path

_Outline the expected implementation route or affected surface._

Medir qué dice `pi auth check` con y sin --no-refresh y con --credentials ante un token vencido o inválido; elegir la señal que distingue ready de inválido sin refrescar en paralelo (por ejemplo, un solo check con refresco serializado por lock de archivo); tests con salidas reales capturadas.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/enrutado/test_cuota.py

## Done When

_Name the observable condition that makes the task complete._

`deskops route accounts` muestra bloqueado un provider OAuth con token inválido.
