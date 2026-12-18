---
sldb:
  by: agent
  at: '2026-12-18T09:02:04Z'
  authority: generated
  via: save_document_payload
id: task-las-29-pills-viejas-sin-trabajo-se-graduan-a-atomo-o-se-retiran
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- fbfca9d43
- desk/retirements.jsonl
- desk/atoms/atom-cada-comando-de-deskops-responde-en-texto-o-json-con-un-sobre-de-error-estable.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.docs
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Las 29 pills viejas sin trabajo se gradúan a átomo o se retiran

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Ninguna pill de desk/contexts/ queda sin work. Cada una de las 29 pills viejas termina de una de tres formas: si un átomo de desk/atoms/ ya dice lo mismo, se retira con deskops pill retire --ref <ese átomo>; si es conocimiento vigente que ningún átomo tiene, se crea el átomo con deskops add atom y la pill se retira con --ref al átomo nuevo; si describe algo que ya no existe (comandos o mecanismos retirados), se retira con la razón. Los documentos que nombran una pill retirada (AGENTS.md, desk/tasks/Board.md, la skill) dejan de nombrarla o pasan a nombrar el átomo.

## Scope

_State what is in scope and what is out of scope._

Entra: desk/contexts/, desk/atoms/ (átomos nuevos), desk/retirements.jsonl, AGENTS.md, desk/tasks/Board.md y la skill si nombran pills. No entra: código, pills con work.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) un trabajador lee cada pill y busca su átomo equivalente (sldb o grep en desk/atoms) y entrega una tabla pill -> destino (atom existente | atom nuevo con su respuesta | obsoleta) con la razón. 2) se revisa la tabla. 3) se ejecutan add atom y pill retire. 4) se quitan las menciones. 5) deskops doctor --root . ya no cuenta pills sin work.

## Validation

_List the checks required before this task can close._

- deskops doctor --root .

## Done When

_Name the observable condition that makes the task complete._

deskops doctor --root . no alerta pills sin work y ls desk/contexts/pill-*.md no lista ninguna de las 29.
