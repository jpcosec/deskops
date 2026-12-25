---
sldb:
  by: agent
  at: '2026-12-25T05:45:00Z'
  authority: generated
  via: create_document
id: task-atar-la-aprobacion-de-diseno-al-contenido-de-la-declaracion-y-evidencia-estructural-enchufable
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
task_type: task.decision
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Atar la aprobación de diseño a la declaración y sumar evidencia estructural

## Rationale

_Explain why this task exists or the business driver behind it._

Huecos 3 y 4. El recibo owner se ancla al contrato de la tarea, no a la declaración. El formato de la declaración sigue abierto: si es un documento SLDB, el ancla de recibos que ya existe lo cubre sin código nuevo. Los productores de evidencia poly/absorción dependen del mismo formato. run_foreign_suite ya envuelve un comando externo como test, y ejecutar validation es la tarea diferida task-la-evidencia-de-tests-corre-la-validacion-de-la-tarea.

Respuesta de la sesión de diseño (25-12, diseno/concilio/entradas/diseno-respuesta-a-deskops.md y acta-26). La declaración será un archivo por brick registrado en SLDB con modelo propio, y el recibo se ancla a ella; modelo y formato salen del piloto (formato de trabajo: juguete/ensayos/COMO-TRABAJAR-g.md). La marca nunca la da quien ejecuta la tarea: la da una persona o un agente diseñador distinto. Pedido pendiente para deskops: negarse a aceptar un recibo owner registrado o aceptado por la misma identidad que ejecuta la tarea; hasta entonces manda la verificación externa al absorber. La marca se exige como regla propia del desk del repo que adopte el flujo, sin tipo de tarea nuevo. No se abre trabajo hasta el piloto en el repo real.

## Goal

_Describe the concrete result this task must produce._

Con el formato de declaración decidido, escribir la tarea de ancla y de productores.

## Scope

_State what is in scope and what is out of scope._

Entra: la decisión de formato. Sale: un recibo propio para archivos sueltos o un bloqueo de edición en deskops (es trabajo de la verificación externa sobre el diff).

## Implementation Path

_Outline the expected implementation route or affected surface._

Espera a la sesión de diseño de antonia-lab.

## Validation

_List the checks required before this task can close._

- Revisión humana de la decisión de formato.

## Done When

_Name the observable condition that makes the task complete._

Existe la tarea derivada o se descarta.
