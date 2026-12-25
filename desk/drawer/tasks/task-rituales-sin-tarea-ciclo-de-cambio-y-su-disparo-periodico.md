---
sldb:
  by: agent
  at: '2026-12-25T05:45:00Z'
  authority: generated
  via: create_document
id: task-rituales-sin-tarea-ciclo-de-cambio-y-su-disparo-periodico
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

# Rituales sin tarea: ciclo de cambio y su disparo periódico

## Rationale

_Explain why this task exists or the business driver behind it._

Hueco 7. Un RitualDoc sin tarea ya se guarda en desk/rituals; una ronda que necesita seguimiento es hoy una task.decision o task.docs cuyo documento es el acta. La cadencia y los umbrales que disparan el ciclo están abiertos en el diseño. El concilio multi-modelo ya está en task-governance-concilio-y-pruebas-sin-contexto-como-mecanismos-que-deskops-levanta-en-scion.

Respuesta de la sesión de diseño (25-12, diseno/concilio/entradas/diseno-respuesta-a-deskops.md y acta-26). La cadencia está decidida (decisión 10) y no es por calendario: un hallazgo entra cuando la misma causa aparece tres veces, o una vez si rompió la principal o pasó en verde algo roto; lo acumulado se revisa al cerrar cada tramo. Hace falta un disparo por conteo de hallazgos, no un cron. No se abre trabajo hasta el piloto en el repo real.

## Goal

_Describe the concrete result this task must produce._

Decidir si hace falta un disparo o una vista para rituales sin tarea.

## Scope

_State what is in scope and what is out of scope._

Entra: la decisión con cadencia definida. Sale: un motor de rituales periódicos sin cadencia decidida.

## Implementation Path

_Outline the expected implementation route or affected surface._

Se reabre cuando el diseño fije la cadencia.

## Validation

_List the checks required before this task can close._

- Revisión humana de JP.

## Done When

_Name the observable condition that makes the task complete._

Hay una decisión registrada.
