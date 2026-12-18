---
sldb:
  by: agent
  at: '2026-12-18T08:11:38Z'
  authority: generated
  via: save_document_payload
id: task-los-documentos-y-la-skill-nombran-solo-comandos-de-deskops-que-existen
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- 85c1c4fc3
- tests/deskops/test_docs_nombran_comandos_vivos.py
- desk/atoms/atom-un-documento-de-deskops-nombra-solo-comandos-que-existen-y-un-test-lo-comprueba.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.docs
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Los documentos y la skill nombran solo comandos de deskops que existen

## Rationale

_Explain why this task exists or the business driver behind it._

Not provided.

## Goal

_Describe the concrete result this task must produce._

Ningún archivo de README.md, docs/*.md (salvo docs/reconstruccion/), .claude/skills/deskops-workflow/SKILL.md ni .claude/skills/deskops-workflow/references/*.md nombra dentro de un bloque o span de código un comando de primer nivel 'deskops <cmd>' que no esté en la superficie actual del CLI. Lo que describía comandos retirados (about, drift, faq, graph, issue, materialize, mcp, queue, retire, runtime, tags, test, integrate, skill, models) se borra o se reescribe con el comando que hoy hace lo mismo. Un test lo comprueba.

## Scope

_State what is in scope and what is out of scope._

Entra: esos documentos y un test nuevo. No entra: docs/reconstruccion/ (es la especificación), cambiar comandos del CLI, desk/.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) tests/deskops/test_docs_nombran_comandos_vivos.py: arma el conjunto de comandos de primer nivel desde el CLI (deskops/surfaces/cli.py build_app o interface.__all__ con sus cli=), recorre los archivos del alcance, extrae 'deskops <palabra>' de spans y bloques de código y falla listando archivo y comando por cada uno que no existe. 2) corregir los documentos hasta que pase. 3) correr la Validation.

## Validation

_List the checks required before this task can close._

- python -m pytest -q -p no:cacheprovider tests/deskops/test_docs_nombran_comandos_vivos.py

## Done When

_Name the observable condition that makes the task complete._

El test nuevo pasa.
