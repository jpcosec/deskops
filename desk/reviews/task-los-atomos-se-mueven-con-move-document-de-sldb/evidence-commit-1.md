---
sldb:
  by: agent
  at: '2026-12-10T21:52:43Z'
  authority: generated
  via: create_document
# review-<task>-<kind>-<n>
id: review-task-los-atomos-se-mueven-con-move-document-de-sldb-evidence-commit-1
# preflight | bundle | reproduction | goldens | owner | node | evidence
kind: evidence
# kind evidence only: tests | commit | atom | materialization | document | external
fact: commit
# kind evidence only: what the producer verified, one item per line
value: 502e182f3270277d509c985b96e5a8e974ec3b04
# doc:<Model>:<id> or empty for reviews of plan nodes
subject: doc:TaskRefactorDoc:task-los-atomos-se-mueven-con-move-document-de-sldb@sha256:37c99de9e70fdc6ef56570ec26fc36c7b7fd30ba923434e48c75916ee6afa3a8
# <plan>/dag.yaml#node:<ID>; empty when subject names a document
subject_ref: ''
# RuntimeProfileDoc name or "human"
engine: deskops-closeout
actor: deskops
# Run evidence directory under runs/, relative to the project root
run_dir: ''
input_sha256: 60b20b9234db99e70a13c08323ba7bf45b6e2464ffdbfbfc0ebdb27228b72ab7
# preflight/bundle: SHA-256 of the input with the TaskDoc replaced by its __contract__ digest
contract_sha256: ''
output_sha256: ''
# pending | accepted | rejected | incomplete
verdict: accepted
reason: 'verified: commit 502e182f3270277d509c985b96e5a8e974ec3b04'
# ISO 8601 timestamp
created_at: '2026-12-10T21:52:41.309625+00:00'
# ISO 8601 timestamp, empty while pending
disposed_at: '2026-12-10T21:52:41.309625+00:00'
disposed_by: deskops
# e.g. system:deskops
tags: []
---

# Closeout evidence commit of task-los-atomos-se-mueven-con-move-document-de-sldb

## Summary

_Summarize what was reviewed and the evidence this receipt records._

closeout verify checked commit: 502e182f3270277d509c985b96e5a8e974ec3b04

## Disposition

_Record the verdict rationale and who disposed of the review._

Verdict accepted: verified: commit 502e182f3270277d509c985b96e5a8e974ec3b04
