---
sldb:
  by: agent
  at: '2026-12-18T12:15:46Z'
  authority: generated
  via: save_document_payload
# review-<task>-<kind>-<n>
id: review-task-flow-deja-de-normalizar-ids-y-de-fijar-el-inicio-a-mano-goldens-1
# preflight | bundle | reproduction | goldens | owner | node | doc | evidence
kind: goldens
# kind evidence only: tests | commit | atom | materialization | document | external
fact: ''
# kind evidence only: what the producer verified, one item per line
value: ''
# doc:st/<Model>/<id> or empty for reviews of plan nodes
subject: doc:st/TaskRefactorDoc/task-flow-deja-de-normalizar-ids-y-de-fijar-el-inicio-a-mano@sha256:0754c534bc0fab6a56664ce388f6c45db1d8552f02e19ea942a2ddf6a55043e1
# <plan>/dag.yaml#node:<ID>; empty when subject names a document
subject_ref: ''
# RuntimeProfileDoc name or "human"
engine: human
actor: claude
# Run evidence directory under runs/, relative to the project root
run_dir: ''
input_sha256: 6280058e8e67b959db8531dc9d77d4ea9984c28f5fd552dfeed0539cf2f2a1d3
# preflight/bundle: SHA-256 of the input with the TaskDoc replaced by its __contract__ digest
contract_sha256: 0754c534bc0fab6a56664ce388f6c45db1d8552f02e19ea942a2ddf6a55043e1
output_sha256: ''
# pending | accepted | rejected | incomplete
verdict: accepted
reason: 'Salida sin cambios: test_flujo fija los ids BPMN (Task_ritual-execution/testing/closeout,
  StartEvent_ritual-execution, Task_cerrada, Task_fuera) y pasó antes y después; view_flow
  sobre el desk real dio los mismos elementos e ids que la versión anterior.'
# ISO 8601 timestamp
created_at: '2026-12-18T12:14:53+00:00'
# ISO 8601 timestamp, empty while pending
disposed_at: '2026-12-18T12:15:33+00:00'
disposed_by: claude
# e.g. system:deskops
tags: []
---

# Goldens review of task-flow-deja-de-normalizar-ids-y-de-fijar-el-inicio-a-mano

## Summary

_Summarize what was reviewed and the evidence this receipt records._

manual goldens review of task-flow-deja-de-normalizar-ids-y-de-fijar-el-inicio-a-mano; evidence: tests/deskops/test_flujo.py

## Disposition

_Record the verdict rationale and who disposed of the review._

Verdict accepted: Salida sin cambios: test_flujo fija los ids BPMN (Task_ritual-execution/testing/closeout, StartEvent_ritual-execution, Task_cerrada, Task_fuera) y pasó antes y después; view_flow sobre el desk real dio los mismos elementos e ids que la versión anterior.; disposed_by claude
