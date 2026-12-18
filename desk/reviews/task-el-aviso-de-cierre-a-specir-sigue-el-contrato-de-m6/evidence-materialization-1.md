---
sldb:
  by: agent
  at: '2026-12-18T12:31:26Z'
  authority: generated
  via: create_document
# review-<task>-<kind>-<n>
id: review-task-el-aviso-de-cierre-a-specir-sigue-el-contrato-de-m6-evidence-materialization-1
# preflight | bundle | reproduction | goldens | owner | node | doc | evidence
kind: evidence
# kind evidence only: tests | commit | atom | materialization | document | external
fact: materialization
# kind evidence only: what the producer verified, one item per line
value: ''
# doc:st/<Model>/<id> or empty for reviews of plan nodes
subject: doc:st/TaskCodeDoc/task-el-aviso-de-cierre-a-specir-sigue-el-contrato-de-m6@sha256:2057daa2baf53ea06a2ad1ce5963d588f31b00e58fbab818797f9fee456d46b1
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
verdict: rejected
reason: not found
# ISO 8601 timestamp
created_at: '2026-12-18T12:31:26+00:00'
# ISO 8601 timestamp, empty while pending
disposed_at: '2026-12-18T12:31:26+00:00'
disposed_by: deskops
# e.g. system:deskops
tags: []
---

# Closeout evidence materialization of task-el-aviso-de-cierre-a-specir-sigue-el-contrato-de-m6

## Summary

_Summarize what was reviewed and the evidence this receipt records._

closeout verify checked materialization: (nothing found)

## Disposition

_Record the verdict rationale and who disposed of the review._

Verdict rejected: not found
