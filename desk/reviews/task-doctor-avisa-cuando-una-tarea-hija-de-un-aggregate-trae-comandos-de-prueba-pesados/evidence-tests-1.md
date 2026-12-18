---
sldb:
  by: agent
  at: '2026-12-18T06:14:46Z'
  authority: generated
  via: create_document
# review-<task>-<kind>-<n>
id: review-task-doctor-avisa-cuando-una-tarea-hija-de-un-aggregate-trae-comandos-de-prueba-pesados-evidence-tests-1
# preflight | bundle | reproduction | goldens | owner | node | doc | evidence
kind: evidence
# kind evidence only: tests | commit | atom | materialization | document | external
fact: tests
# kind evidence only: what the producer verified, one item per line
value: tests/deskops/test_validacion_pesada.py
# doc:st/<Model>/<id> or empty for reviews of plan nodes
subject: doc:st/TaskCodeDoc/task-doctor-avisa-cuando-una-tarea-hija-de-un-aggregate-trae-comandos-de-prueba-pesados@sha256:a463fdc999eac2242dc8ddf6fa6d367b52fe646f9228f590792911b0d97918e4
# <plan>/dag.yaml#node:<ID>; empty when subject names a document
subject_ref: ''
# RuntimeProfileDoc name or "human"
engine: deskops-closeout
actor: deskops
# Run evidence directory under runs/, relative to the project root
run_dir: ''
input_sha256: ''
# preflight/bundle: SHA-256 of the input with the TaskDoc replaced by its __contract__ digest
contract_sha256: ''
output_sha256: ''
# pending | accepted | rejected | incomplete
verdict: accepted
reason: verified
# ISO 8601 timestamp
created_at: '2026-12-18T06:14:40+00:00'
# ISO 8601 timestamp, empty while pending
disposed_at: '2026-12-18T06:14:40+00:00'
disposed_by: deskops
# e.g. system:deskops
tags: []
---

# Closeout evidence tests of task-doctor-avisa-cuando-una-tarea-hija-de-un-aggregate-trae-comandos-de-prueba-pesados

## Summary

_Summarize what was reviewed and the evidence this receipt records._

closeout verify checked tests: tests/deskops/test_validacion_pesada.py

## Disposition

_Record the verdict rationale and who disposed of the review._

Verdict accepted: verified
