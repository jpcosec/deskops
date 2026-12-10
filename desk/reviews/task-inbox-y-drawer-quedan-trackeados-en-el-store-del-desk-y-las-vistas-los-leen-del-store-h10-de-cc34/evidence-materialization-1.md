---
sldb:
  by: agent
  at: '2026-12-10T23:43:48Z'
  authority: generated
  via: create_document
# review-<task>-<kind>-<n>
id: review-task-inbox-y-drawer-quedan-trackeados-en-el-store-del-desk-y-las-vistas-los-leen-del-store-h10-de-cc34-evidence-materialization-1
# preflight | bundle | reproduction | goldens | owner | node | evidence
kind: evidence
# kind evidence only: tests | commit | atom | materialization | document | external
fact: materialization
# kind evidence only: what the producer verified, one item per line
value: 'materialization-cc32-data-desk-declaration-yaml

  materialization-cc35a-commands-message

  materialization-cc36-data-desk-declaration-yaml

  materialization-closeout-graph-desk-view-snapshot

  materialization-conversation-deskops-cli-commands-message-py

  materialization-deskops-ui-view-command

  materialization-deskops-ui-view-service

  materialization-deskops-ui-view-tests

  materialization-drawer-deskops-cli-commands-drawer-py

  materialization-drawer-tests-test-inbox-promote-cli-gaps-py

  materialization-forced-advance-never-closes-regressions

  materialization-identity-deskops-cli-commands-message-py

  materialization-identity-tests-test-message-delivery-py

  materialization-messages-deskops-cli-commands-message-py

  materialization-messages-tests-test-inbox-promote-cli-gaps-py

  materialization-ownership-deskops-cli-commands-message-py

  materialization-tags-deskops-data-desk-declaration-yaml

  materialization-tests-de-entrega-de-deskops-message'
# doc:<Model>:<id> or empty for reviews of plan nodes
subject: doc:TaskCodeDoc:task-inbox-y-drawer-quedan-trackeados-en-el-store-del-desk-y-las-vistas-los-leen-del-store-h10-de-cc34@sha256:e919f6d56a7555c3d83fce28f2f8520764dd5434924f8442ad768e4c3e4bd165
# <plan>/dag.yaml#node:<ID>; empty when subject names a document
subject_ref: ''
# RuntimeProfileDoc name or "human"
engine: deskops-closeout
actor: deskops
# Run evidence directory under runs/, relative to the project root
run_dir: ''
input_sha256: d4eb553155b6106399a1e5e8d9c7a725cd7288d63515f317b0c7bc5cde65a1b8
# preflight/bundle: SHA-256 of the input with the TaskDoc replaced by its __contract__ digest
contract_sha256: ''
output_sha256: ''
# pending | accepted | rejected | incomplete
verdict: rejected
reason: 'Changed file has no atom/materialization link and no routed follow-up reference.
  Accepted links: an atom declared in the task''s atoms or references whose provenance
  or text cites this path (or a directory containing it), a graph edge from the file
  to an atom, or a materialization whose target_identity is the file; a routed follow-up
  is a task:<id>, issue:<id> or desk/tasks|desk/drawer .md path in references.; Changed
  file has no atom/materialization link and no routed follow-up reference. Accepted
  links: an atom declared in the task''s atoms or references whose provenance or text
  cites this path (or a directory containing it), a graph edge from the file to an
  atom, or a materialization whose target_identity is the file; a routed follow-up
  is a task:<id>, issue:<id> or desk/tasks|desk/drawer .md path in references.'
# ISO 8601 timestamp
created_at: '2026-12-10T23:43:46.271478+00:00'
# ISO 8601 timestamp, empty while pending
disposed_at: '2026-12-10T23:43:46.271478+00:00'
disposed_by: deskops
# e.g. system:deskops
tags: []
---

# Closeout evidence materialization of task-inbox-y-drawer-quedan-trackeados-en-el-store-del-desk-y-las-vistas-los-leen-del-store-h10-de-cc34

## Summary

_Summarize what was reviewed and the evidence this receipt records._

closeout verify checked materialization: materialization-cc32-data-desk-declaration-yaml, materialization-cc35a-commands-message, materialization-cc36-data-desk-declaration-yaml, materialization-closeout-graph-desk-view-snapshot, materialization-conversation-deskops-cli-commands-message-py, materialization-deskops-ui-view-command, materialization-deskops-ui-view-service, materialization-deskops-ui-view-tests, materialization-drawer-deskops-cli-commands-drawer-py, materialization-drawer-tests-test-inbox-promote-cli-gaps-py, materialization-forced-advance-never-closes-regressions, materialization-identity-deskops-cli-commands-message-py, materialization-identity-tests-test-message-delivery-py, materialization-messages-deskops-cli-commands-message-py, materialization-messages-tests-test-inbox-promote-cli-gaps-py, materialization-ownership-deskops-cli-commands-message-py, materialization-tags-deskops-data-desk-declaration-yaml, materialization-tests-de-entrega-de-deskops-message

## Disposition

_Record the verdict rationale and who disposed of the review._

Verdict rejected: Changed file has no atom/materialization link and no routed follow-up reference. Accepted links: an atom declared in the task's atoms or references whose provenance or text cites this path (or a directory containing it), a graph edge from the file to an atom, or a materialization whose target_identity is the file; a routed follow-up is a task:<id>, issue:<id> or desk/tasks|desk/drawer .md path in references.; Changed file has no atom/materialization link and no routed follow-up reference. Accepted links: an atom declared in the task's atoms or references whose provenance or text cites this path (or a directory containing it), a graph edge from the file to an atom, or a materialization whose target_identity is the file; a routed follow-up is a task:<id>, issue:<id> or desk/tasks|desk/drawer .md path in references.
