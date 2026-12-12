---
sldb:
  by: agent
  at: '2026-12-12T16:00:48Z'
  authority: generated
  via: create_document
id: task-desk-migrate-adopta-o-quita-los-routinedoc-viejos-un-store-que-declara-deskops-models-routinedoc-no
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

# desk migrate adopta o quita los RoutineDoc viejos: un store que declara deskops.models:RoutineDoc no deja inaccesible el desk

## Rationale

_Explain why this task exists or the business driver behind it._

RoutineDoc ya no existe en deskops.models. Los desks que lo siguen declarando en .sldb/store.yaml (ftcourier_chatbots, nota 20261212-061301-alert-desk-migrate-falla-en-ftcourier-chatbots-routinedoc-no-existe-en-deskops-models; UIs/marcado, reportado por la sesión de specIR el 2026-12-12) fallan en todo comando, incluido 'deskops desk migrate --root .', que es lo que propone doctor, y 'message send'.

## Goal

_Describe the concrete result this task must produce._

deskops desk migrate abre un store que declara modelos de deskops ya retirados (RoutineDoc), los quita de la declaración o los adopta en su sucesor y deja el desk usable; doctor propone ese mismo comando.

## Scope

_State what is in scope and what is out of scope._

Entra: la migración del modelo retirado (dónde terminaron las rutinas, y qué pasa con los documentos RoutineDoc existentes: se retiran o se re-trackean bajo el modelo vigente), un test con un desk sintético que declara RoutineDoc. Si sldb no puede abrir un store con un modelo que no importa, el hueco va a sldb por nota; no se edita store.yaml a mano. No entra: migrar los desks reales (lo hacen sus dueños).

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/services/desk_migrate.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_desk_migrate.py tests/test_doctor_sldb_layout.py

## Done When

_Name the observable condition that makes the task complete._

Test: un desk sintético con RoutineDoc declarado y un documento suyo; deskops desk migrate termina en 0 y después deskops doctor y message send funcionan. Falla sin el cambio.
