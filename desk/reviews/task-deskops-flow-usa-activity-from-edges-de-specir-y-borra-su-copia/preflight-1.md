---
sldb:
  by: agent
  at: '2026-12-18T11:59:29Z'
  authority: generated
  via: save_document_payload
# review-<task>-<kind>-<n>
id: review-task-deskops-flow-usa-activity-from-edges-de-specir-y-borra-su-copia-preflight-1
# preflight | bundle | reproduction | goldens | owner | node | doc | evidence
kind: preflight
# kind evidence only: tests | commit | atom | materialization | document | external
fact: ''
# kind evidence only: what the producer verified, one item per line
value: ''
# doc:st/<Model>/<id> or empty for reviews of plan nodes
subject: doc:st/TaskCodeDoc/task-deskops-flow-usa-activity-from-edges-de-specir-y-borra-su-copia@sha256:d48e1d5ee03d1d4cdfe60c41570442165ea2c9ee7dcf0a1530ac960e705500bb
# <plan>/dag.yaml#node:<ID>; empty when subject names a document
subject_ref: ''
# RuntimeProfileDoc name or "human"
engine: runtime-claude-haiku-reviewer
actor: deskops
# Run evidence directory under runs/, relative to the project root
run_dir: runs/subagents/review-task-deskops-flow-usa-activity-from-edges-de-specir-y-borra-su-copia/context-review/task-deskops-flow-usa-activity-from-edges-de-specir-y-borra-su-copia/preflight/5361b5272f87740db73988d90a992d442a32d5a6737e5110381b4337d83bc817/attempt-1
input_sha256: 5361b5272f87740db73988d90a992d442a32d5a6737e5110381b4337d83bc817
# preflight/bundle: SHA-256 of the input with the TaskDoc replaced by its __contract__ digest
contract_sha256: d48e1d5ee03d1d4cdfe60c41570442165ea2c9ee7dcf0a1530ac960e705500bb
output_sha256: f2d0ef6438af7200288955b98759aada7475accd9d0ad05a9ccea33a05982566
# pending | accepted | rejected | incomplete
verdict: accepted
reason: 'Entendida. Decisiones: motivo = M4g de specIR, que pidió que deskops use
  su función y borre la copia; las notas son ''Activación por tipo: <tipos>'' sobre
  el ritual de entrada, desde rule-activation-*; render_to_file escribe el .bpmn en
  un directorio temporal (sale el YAML intermedio, no el directorio de salida); terminal
  = attributes.terminal, cerrada si sets.status es closed; _spec y _label solo se
  usan en flujo.py; test_flujo comprueba los ids Task_<ritual>, el StartEvent del
  ritual de entrada y Task_cerrada/Task_fuera.'
# ISO 8601 timestamp
created_at: '2026-12-18T11:57:09+00:00'
# ISO 8601 timestamp, empty while pending
disposed_at: '2026-12-18T11:59:19+00:00'
disposed_by: deskops
# e.g. system:deskops
tags: []
---

# Preflight review of task-deskops-flow-usa-activity-from-edges-de-specir-y-borra-su-copia

## Summary

_Summarize what was reviewed and the evidence this receipt records._

preflight review of task-deskops-flow-usa-activity-from-edges-de-specir-y-borra-su-copia

## Disposition

_Record the verdict rationale and who disposed of the review._

Verdict accepted: Entendida. Decisiones: motivo = M4g de specIR, que pidió que deskops use su función y borre la copia; las notas son 'Activación por tipo: <tipos>' sobre el ritual de entrada, desde rule-activation-*; render_to_file escribe el .bpmn en un directorio temporal (sale el YAML intermedio, no el directorio de salida); terminal = attributes.terminal, cerrada si sets.status es closed; _spec y _label solo se usan en flujo.py; test_flujo comprueba los ids Task_<ritual>, el StartEvent del ritual de entrada y Task_cerrada/Task_fuera.; disposed_by deskops
