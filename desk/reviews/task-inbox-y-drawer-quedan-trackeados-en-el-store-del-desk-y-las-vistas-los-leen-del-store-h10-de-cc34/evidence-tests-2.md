---
sldb:
  by: agent
  at: '2026-12-10T23:44:31Z'
  authority: generated
  via: create_document
# review-<task>-<kind>-<n>
id: review-task-inbox-y-drawer-quedan-trackeados-en-el-store-del-desk-y-las-vistas-los-leen-del-store-h10-de-cc34-evidence-tests-2
# preflight | bundle | reproduction | goldens | owner | node | evidence
kind: evidence
# kind evidence only: tests | commit | atom | materialization | document | external
fact: tests
# kind evidence only: what the producer verified, one item per line
value: tests/test_view.py
# doc:<Model>:<id> or empty for reviews of plan nodes
subject: doc:TaskCodeDoc:task-inbox-y-drawer-quedan-trackeados-en-el-store-del-desk-y-las-vistas-los-leen-del-store-h10-de-cc34@sha256:404c084ff9705befbc035ccec9dc00d662865160b09cb459e09e74202bc659a3
# <plan>/dag.yaml#node:<ID>; empty when subject names a document
subject_ref: ''
# RuntimeProfileDoc name or "human"
engine: deskops-closeout
actor: deskops
# Run evidence directory under runs/, relative to the project root
run_dir: ''
input_sha256: 285db0a3576384c1ecadf573ba6bff71c5ceea315cde0d376954db1f46a728b2
# preflight/bundle: SHA-256 of the input with the TaskDoc replaced by its __contract__ digest
contract_sha256: ''
output_sha256: ''
# pending | accepted | rejected | incomplete
verdict: accepted
reason: 'verified: tests tests/test_view.py'
# ISO 8601 timestamp
created_at: '2026-12-10T23:44:31.095164+00:00'
# ISO 8601 timestamp, empty while pending
disposed_at: '2026-12-10T23:44:31.095164+00:00'
disposed_by: deskops
# e.g. system:deskops
tags: []
---

# Closeout evidence tests of task-inbox-y-drawer-quedan-trackeados-en-el-store-del-desk-y-las-vistas-los-leen-del-store-h10-de-cc34

## Summary

_Summarize what was reviewed and the evidence this receipt records._

closeout verify checked tests: tests/test_view.py

## Disposition

_Record the verdict rationale and who disposed of the review._

Verdict accepted: verified: tests tests/test_view.py
