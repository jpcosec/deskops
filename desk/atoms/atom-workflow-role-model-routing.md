---
id: atom-workflow-role-model-routing
title: Workflow role model routing
five_wh_one_plus: how
tags:
- system:deskops
- topic:roles
- topic:model-routing
---

# Workflow role model routing

## Answer

The model of each role is not fixed: `deskops/enrutado` decides it at every dispatch from the role, Jev's judgement of the task, OpenRouter prices and strength, and the quota left in each account. The zero-context reviewer searches downward (the weakest available model, because a worse model tests the brief better). Executor and tester search upward, among models whose strength reaches the threshold for the task's difficulty, and the tester never repeats the vendor of the task's executor. Free models enter the pool with or without a benchmark; by default one without a benchmark serves only the reviewer. `deskops route explain <rol> --task <id>` shows the decision and `deskops route accounts` the state of the accounts.
