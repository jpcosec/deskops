---
sldb:
  by: agent
  at: '2026-12-10T23:05:37Z'
  authority: generated
  via: save_document_payload
# review-<task>-<kind>-<n>
id: review-task-los-tags-usan-tag-namespaces-y-tag-tree-de-sldb-goldens-1
# preflight | bundle | reproduction | goldens | owner | node | evidence
kind: goldens
# kind evidence only: tests | commit | atom | materialization | document | external
fact: ''
# kind evidence only: what the producer verified, one item per line
value: ''
# doc:<Model>:<id> or empty for reviews of plan nodes
subject: doc:TaskRefactorDoc:task-los-tags-usan-tag-namespaces-y-tag-tree-de-sldb@sha256:2452b68f075ae0ba22f5d90175794cbb4b045d96a2674df568aff1008aa09542
# <plan>/dag.yaml#node:<ID>; empty when subject names a document
subject_ref: ''
# RuntimeProfileDoc name or "human"
engine: human
actor: deskops
# Run evidence directory under runs/, relative to the project root
run_dir: ''
input_sha256: 90c390d5bd11b040779ec9e9a9d874ed54037198657bfc3c30c26f3a571afac4
# preflight/bundle: SHA-256 of the input with the TaskDoc replaced by its __contract__ digest
contract_sha256: ''
output_sha256: ''
# pending | accepted | rejected | incomplete
verdict: accepted
reason: Los diffs de los goldens cambian solo lo que trae el cambio (registro en store.yaml,
  reglas ADR y grafo ya integrados).
# ISO 8601 timestamp
created_at: '2026-12-10T23:05:26.443113+00:00'
# ISO 8601 timestamp, empty while pending
disposed_at: '2026-12-10T23:05:35.743633+00:00'
disposed_by: deskops
# e.g. system:deskops
tags: []
---

# Goldens review of task-los-tags-usan-tag-namespaces-y-tag-tree-de-sldb

## Summary

_Summarize what was reviewed and the evidence this receipt records._

goldens receipt recorded by deskops; evidence: tests/fixtures/golden/help/deskops_atoms_add-namespace.txt, tests/fixtures/golden/scaffold/init.json

## Disposition

_Record the verdict rationale and who disposed of the review._

Verdict accepted: Los diffs de los goldens cambian solo lo que trae el cambio (registro en store.yaml, reglas ADR y grafo ya integrados).
