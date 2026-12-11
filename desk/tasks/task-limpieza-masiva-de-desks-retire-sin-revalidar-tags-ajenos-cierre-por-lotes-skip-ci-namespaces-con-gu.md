---
sldb:
  by: agent
  at: '2026-12-11T23:05:15Z'
  authority: generated
  via: create_document
id: task-limpieza-masiva-de-desks-retire-sin-revalidar-tags-ajenos-cierre-por-lotes-skip-ci-namespaces-con-gu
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

# Limpieza masiva de desks: retire sin revalidar tags ajenos, cierre por lotes, skip ci, namespaces con guion, razón en atoms delete y recibos con la tarea

## Rationale

_Explain why this task exists or the business driver behind it._

Al limpiar desks grandes aparecieron seis huecos: (1) retire/closeout fallan si el documento que cita tiene un tag de namespace no declarado, porque al quitar la referencia se revalida toda su lista de tags; (2) supersede hace un commit por tarea (200 tareas = 200 commits y más de 2 horas); (3) los commits de closeout sin [skip ci] aunque solo tocan desk/ y .sldb/; (4) atoms add-namespace exige ^[a-z][a-z0-9_]*$ (deskops/atom_tags.py, add_namespace) y no acepta ruta-critica:1 ni hay tags rename; (5) atoms delete no recibe --reason/--ref y la razón de retire solo se imprime; (6) al cerrar una tarea sus recibos en desk/reviews/<tarea>/ quedan huérfanos.

## Goal

_Describe the concrete result this task must produce._

Al quitar una referencia solo se valida el campo editado; supersede acepta varias tareas con un solo commit con los trailers de cada una; el commit de solo-desk lleva [skip ci] por regla u opción; add-namespace acepta guiones o existe `tags rename`; atoms delete acepta --reason/--ref y retire deja registro; cerrar una tarea retira sus recibos o los nombra.

## Scope

_State what is in scope and what is out of scope._

Entra: los seis puntos en deskops. No entra: limpiar ningún desk concreto (eso lo hace cada agente con estas herramientas) ni declarar namespaces retroactivamente.

## Implementation Path

_Outline the expected implementation route or affected surface._

deskops/atom_tags.py, deskops/services/retire.py, deskops/services/closure.py, deskops/cli/commands/atoms.py

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/test_atoms_cli.py tests/test_closeout_gates.py tests/test_cli.py

## Done When

_Name the observable condition that makes the task complete._

Un test reproduce el retire con tag no declarado y pasa; un test cierra dos tareas con un solo commit; un test declara ruta-critica o renombra un tag en todas las tareas.
