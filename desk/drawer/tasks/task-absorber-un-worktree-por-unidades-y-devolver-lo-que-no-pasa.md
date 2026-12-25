---
sldb:
  by: agent
  at: '2026-12-25T05:45:00Z'
  authority: generated
  via: create_document
id: task-absorber-un-worktree-por-unidades-y-devolver-lo-que-no-pasa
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

# Absorber un worktree por unidades y devolver lo que no pasa

## Rationale

_Explain why this task exists or the business driver behind it._

Huecos 1 y 2. El propio diseño lo deja abierto: la regla de partición en unidades se debe validar en un piloto real y no está decidido cómo convive con el cierre atómico (patron/trabajo.md y gobernanza.md, Abierto). Prototipo: juguete/absorber.py. Hoy se expresa así: la tarea sigue abierta, la absorción integra commits parciales, deskops advance task --back la devuelve a ejecución, deskops ask guarda las preguntas y closeout cierra una sola vez al final.

Respuesta de la sesión de diseño (25-12, diseno/concilio/entradas/diseno-respuesta-a-deskops.md y acta-26). Todo trabajo de un agente entra por absorción, verificado fuera del agente y por unidades; una tarea cubre una unidad y un worktree con más de una se parte (decisión 5). El informe es el del laboratorio (juguete/absorciones/gi.md, gh.md, libre.md, preg.md): una línea de resultado; commit de la principal antes y después; secciones Absorbido, Devuelto (razón y qué hacer por unidad), Fuera de la estructura, Generado editado a mano, Código que cambió sin que cambie su declaración y Preguntas de quien implementa. Salida 0 si entró todo, 2 si algo se devolvió o hay preguntas, 3 si no se pudo integrar. Como recibo basta el Markdown con esos encabezados; pasa a modelo SLDB cuando corra el piloto. No se abre trabajo hasta el piloto en el repo real.

## Goal

_Describe the concrete result this task must produce._

Decidir si deskops ofrece la absorción por unidades y qué recibo deja, con la evidencia del piloto.

## Scope

_State what is in scope and what is out of scope._

Entra: la decisión y el formato del informe como recibo. Sale: implementarla antes del piloto.

## Implementation Path

_Outline the expected implementation route or affected surface._

Se reabre cuando el piloto en el repo real haya corrido.

## Validation

_List the checks required before this task can close._

- Revisión humana de JP sobre el informe del piloto.

## Done When

_Name the observable condition that makes the task complete._

Hay una decisión registrada.
