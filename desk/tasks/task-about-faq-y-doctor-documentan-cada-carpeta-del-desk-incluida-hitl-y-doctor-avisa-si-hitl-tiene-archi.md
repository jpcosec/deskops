---
sldb:
  by: agent
  at: '2026-12-11T23:05:05Z'
  authority: generated
  via: create_document
id: task-about-faq-y-doctor-documentan-cada-carpeta-del-desk-incluida-hitl-y-doctor-avisa-si-hitl-tiene-archi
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
from_drawer: desk/drawer/tasks/task-rol-de-desk-hitl-about-faq-y-doctor-documentan-cada-carpeta-del-desk-y-doctor-avisa-si-hitl-tiene-ar.md
---

# about, faq y doctor documentan cada carpeta del desk, incluida hitl/, y doctor avisa si hitl/ tiene archivos de agentes

## Rationale

_Explain why this task exists or the business driver behind it._

No está escrito para qué sirve desk/hitl ni el resto de carpetas del desk, y en MEPU hitl/ acumula archivos de agentes. El borrador del drawer quedó sin preparar (preflight rechazado el 2026-11-21): falta el Implementation Path concreto, las decisiones de diseño y el nombre del test antes de revisar de nuevo.

## Goal

_Describe the concrete result this task must produce._

`deskops about` y `deskops faq` describen cada carpeta de desk/ (incluida hitl/), con el criterio de «para el humano» declarado como dato, y doctor emite una alerta cuando desk/hitl/ contiene archivos que no son para el humano.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/about.py, el faq del paquete (deskops/data/faq.md), doctor (deskops/cli/commands/doctor.py) y preparar el borrador (Implementation Path, diseño, nombre del test) antes de promoverlo. No entra: mover ni borrar archivos de hitl/ de ningún desk.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/about.py, deskops/data/faq.md, deskops/cli/commands/doctor.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_doctor_alerts.py tests/test_cli.py

## Done When

_Name the observable condition that makes the task complete._

about y faq nombran cada carpeta de desk/, y un test con un archivo de agente en hitl/ produce la alerta mientras uno humano no.
