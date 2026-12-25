---
sldb:
  by: agent
  at: '2026-12-25T05:45:00Z'
  authority: generated
  via: create_document
id: task-cabos-hallados-al-cerrar-los-huecos-polylith
status: deferred
summary: ''
tags: []
current_node: ''
history: []
references:
- desk/inbox/20261225-023714-suggestion-huecos-de-deskops-para-el-flujo-polylith-antonia-lab-desde-el-acta-25.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Cabos hallados al cerrar los huecos Polylith

## Rationale

_Explain why this task exists or the business driver behind it._

Hallados por ejecutores y tester el 2026-12-25: (1) una pregunta respondida con la tarea ya en ritual-closeout queda en desk/questions apuntando a una tarea borrada; (2) el átomo y la doc del gate de tests dicen que solo cuentan .py y que se excluyen rutas fuera del root, .venv, site-packages y node_modules, y _looks_like_test no lo hace; (3) la ayuda de desk update aún dice que --apply solo repara el merge driver; (4) deskops/data/faq.md, docs/faq.md, docs/quickstart.md y docs/operator-manual.md nombran solo tests/.

## Goal

_Describe the concrete result this task must produce._

Cada uno de los cuatro queda corregido o descartado con razón.

## Scope

_State what is in scope and what is out of scope._

Entra: esos cuatro. Sale: cambios de comportamiento no listados.

## Implementation Path

_Outline the expected implementation route or affected surface._

Por separado; cada uno es independiente.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/deskops

## Done When

_Name the observable condition that makes the task complete._

No queda ninguno abierto sin decisión.
