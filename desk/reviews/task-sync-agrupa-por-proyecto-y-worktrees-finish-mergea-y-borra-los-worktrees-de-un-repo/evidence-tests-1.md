---
sldb:
  by: agent
  at: '2026-12-22T02:50:20Z'
  authority: generated
  via: create_document
# review-<task>-<kind>-<n>
id: review-task-sync-agrupa-por-proyecto-y-worktrees-finish-mergea-y-borra-los-worktrees-de-un-repo-evidence-tests-1
# preflight | bundle | reproduction | goldens | owner | node | doc | evidence
kind: evidence
# kind evidence only: tests | commit | atom | materialization | document | external
fact: tests
# kind evidence only: what the producer verified, one item per line
value: 'tests/deskops/test_worktrees.py

  tests/deskops/test_sync.py

  tests/deskops/test_sync.py

  tests/deskops/test_worktrees.py'
# doc:st/<Model>/<id> or empty for reviews of plan nodes
subject: doc:st/TaskCodeDoc/task-sync-agrupa-por-proyecto-y-worktrees-finish-mergea-y-borra-los-worktrees-de-un-repo@sha256:e6a904247e52b761cfc60aa999e10c1ce044e26ae9a9292d9b4ec8d594daec07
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
created_at: '2026-12-22T02:50:09+00:00'
# ISO 8601 timestamp, empty while pending
disposed_at: '2026-12-22T02:50:09+00:00'
disposed_by: deskops
# e.g. system:deskops
tags: []
---

# Closeout evidence tests of task-sync-agrupa-por-proyecto-y-worktrees-finish-mergea-y-borra-los-worktrees-de-un-repo

## Summary

_Summarize what was reviewed and the evidence this receipt records._

closeout verify checked tests: tests/deskops/test_worktrees.py, tests/deskops/test_sync.py, tests/deskops/test_sync.py, tests/deskops/test_worktrees.py

## Disposition

_Record the verdict rationale and who disposed of the review._

Verdict accepted: verified
