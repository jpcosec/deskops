---
id: ritual-closeout
steps: []
next_actions:
- Confirm passing validation evidence and pill coverage.
- Remove the task from the active board and delete the resolved task file when ready.
- Untrack the store entry if tracked.
- Create one atomic closing commit.
advance_when:
- Closeout ritual obligations are satisfied.
tags: []
---

# Closeout ritual

Close a {desk_name} task only after validation passes, any durable knowledge from bound pills is linked to an atom when needed, the board is updated, and the final change is ready to commit.

Every close takes a declared edge of the lifecycle graph from the task's real node; no close writes a status directly. The normal close takes `task_completes`. The alternative closes are manual edges declared the same way, taken only by their own route:

- `superseded` (`deskops closeout supersede`): the task's subject no longer exists; a reason and a resolvable ref are the evidence. Sets `status: superseded`.
- `resolved-by` (`deskops closeout resolved-by`): the task's work already entered the history, for example through a PR; a reason, a commit ref and the tests its type declares are the evidence. Sets `status: resolved`.
- `legacy-resolved` (`deskops closeout retire`): the task was already resolved before the lifecycle existed; it keeps its status and a reason and a commit ref are the evidence.
