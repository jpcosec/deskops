---
sldb:
  by: agent
  at: '2026-12-10T21:52:53Z'
  authority: generated
  via: save_document_payload
# review-<task>-<kind>-<n>
id: review-task-los-atomos-se-mueven-con-move-document-de-sldb-goldens-1
# preflight | bundle | reproduction | goldens | owner | node | evidence
kind: goldens
# kind evidence only: tests | commit | atom | materialization | document | external
fact: ''
# kind evidence only: what the producer verified, one item per line
value: ''
# doc:<Model>:<id> or empty for reviews of plan nodes
subject: doc:TaskRefactorDoc:task-los-atomos-se-mueven-con-move-document-de-sldb@sha256:37c99de9e70fdc6ef56570ec26fc36c7b7fd30ba923434e48c75916ee6afa3a8
# <plan>/dag.yaml#node:<ID>; empty when subject names a document
subject_ref: ''
# RuntimeProfileDoc name or "human"
engine: human
actor: deskops
# Run evidence directory under runs/, relative to the project root
run_dir: ''
input_sha256: ff91dce33a4e7b138aaee519b8c3c3cd6571cc83db74fd2a73b8ee8fabd74095
# preflight/bundle: SHA-256 of the input with the TaskDoc replaced by its __contract__ digest
contract_sha256: ''
output_sha256: ''
# pending | accepted | rejected | incomplete
verdict: accepted
reason: salida igual; tests de reorganize sin cambios
# ISO 8601 timestamp
created_at: '2026-12-10T21:52:44.144927+00:00'
# ISO 8601 timestamp, empty while pending
disposed_at: '2026-12-10T21:52:52.277489+00:00'
disposed_by: deskops
# e.g. system:deskops
tags: []
---

# Goldens review of task-los-atomos-se-mueven-con-move-document-de-sldb

## Summary

_Summarize what was reviewed and the evidence this receipt records._

goldens receipt recorded by deskops; evidence: tests/fixtures/golden/help/deskops_atoms_reorganize.txt

## Disposition

_Record the verdict rationale and who disposed of the review._

Verdict accepted: salida igual; tests de reorganize sin cambios
