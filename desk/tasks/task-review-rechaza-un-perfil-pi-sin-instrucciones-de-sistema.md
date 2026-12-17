---
sldb:
  by: agent
  at: '2026-12-17T19:33:22Z'
  authority: generated
  via: save_document_payload
id: task-review-rechaza-un-perfil-pi-sin-instrucciones-de-sistema
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references:
- desk/inbox/20261217-163227-unclear-review-con-un-perfil-pi-omite-las-instrucciones-en-silencio-en-core-rev.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# review rechaza un perfil pi sin instrucciones de sistema

## Rationale

_Explain why this task exists or the business driver behind it._

Con un perfil pi sin system_prompt_flag, deskops review omite las instrucciones en silencio: el modelo revisa sin saber qué secciones se piden y el recibo sale technical_failure como si fallara el modelo. specIR perdió cinco revisiones así.

## Goal

_Describe the concrete result this task must produce._

En deskops/core/review.py, _argv (la rama pi) lanza DomainError antes de correr el modelo cuando el perfil no trae system_prompt_flag o no trae system_prompt. El mensaje nombra el id del perfil y la clave que falta, por ejemplo: "RuntimeProfileDoc 'runtime-x': falta system_prompt_flag; sin él el revisor no recibe las instrucciones". Un perfil pi con las dos claves sigue funcionando igual que hoy. La rama claude no cambia.

## Scope

_State what is in scope and what is out of scope._

Dentro: la función _argv de deskops/core/review.py y un test en tests/surfaces/test_review_engine.py (archivo existente). Fuera: deskops2, la rama claude, los perfiles en desk/runtimes/, el texto de los recibos.

## Implementation Path

_Outline the expected implementation route or affected surface._

1. En _argv, si falta engine['system_prompt_flag'] o engine['system_prompt'] (vacío o ausente), raise DomainError con el id del perfil (engine.get('id')) y el nombre de la clave que falta (la primera que falte, en ese orden). 2. Agregar a tests/surfaces/test_review_engine.py, siguiendo cómo ese archivo ya parchea _load_engine y el runner: (a) perfil pi sin system_prompt_flag: la revisión lanza DomainError cuyo texto contiene el id del perfil y 'system_prompt_flag', y el runner no se llama; (b) perfil pi sin system_prompt: igual con 'system_prompt'. Si algún test existente de ese archivo o de tests/surfaces/test_review_command.py usa un perfil pi sin esas claves, agregárselas al perfil del test.

## Validation

_List the checks required before this task can close._

- SLDB_NO_RESIDENT=1 python -m pytest -q tests/surfaces/test_review_engine.py tests/surfaces/test_review_command.py

## Done When

_Name the observable condition that makes the task complete._

Los dos casos nuevos pasan y los tests existentes de los dos archivos de Validation siguen pasando.
