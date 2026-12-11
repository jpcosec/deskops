---
sldb:
  by: agent
  at: '2026-12-11T23:05:16Z'
  authority: generated
  via: create_document
id: task-deskops-doctor-no-marca-layout-viejo-por-sldb-runtime-ni-falla-al-importar-las-clases-del-desk-en-un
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
task_type: task.debug
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# deskops doctor no marca layout viejo por .sldb/runtime ni falla al importar las clases del desk en un worktree limpio

## Rationale

_Explain why this task exists or the business driver behind it._

En dev (05-12, antes de cualquier cambio) doctor termina en error: marca como layout viejo que exista .sldb/runtime/ (donde make codigo-doc escribe su grafo; la señal está en deskops/sldb_layout.py:25), dice que no puede importar ReviewDoc, los Task*Doc y AtomAdrDoc, y lista como editados muchos documentos porque cambió el contrato de sus modelos.

## Goal

_Describe the concrete result this task must produce._

doctor --root . en un worktree limpio de dev termina sin error: .sldb/runtime/ no es señal de layout viejo, las clases del desk se importan desde el checkout correcto y un cambio de contrato de modelo no se reporta como documento editado en masa.

## Scope

_State what is in scope and what is out of scope._

Entra: old_layout_message/señales en deskops/sldb_layout.py, el camino de importación de modelos de doctor (deskops/cli/commands/doctor.py:60) y cómo se comparan contratos. No entra: arreglar el desk de dev ni el layout de .sldb en sldb.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/sldb_layout.py, deskops/cli/commands/doctor.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_doctor_sldb_layout.py tests/test_doctor_model_registration.py tests/test_doctor_alerts.py

## Done When

_Name the observable condition that makes the task complete._

doctor en un worktree limpio con .sldb/runtime/ presente sale sin el error de layout viejo ni el de importación, reproducido en un test con un desk temporal.
