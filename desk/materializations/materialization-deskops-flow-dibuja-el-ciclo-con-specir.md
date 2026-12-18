---
sldb:
  by: agent
  at: '2026-12-18T12:11:16Z'
  authority: generated
  via: create_document
id: materialization-deskops-flow-dibuja-el-ciclo-con-specir
title: deskops flow dibuja el ciclo con specIR
source_atoms:
- atom-deskops-flow-dibuja-el-ciclo-de-vida-con-el-activity-de-specir
target_kind: doc
target_identity: docs/operator-manual.md
validation:
- python -m pytest -q -p no:cacheprovider tests/deskops/test_flujo.py
tags:
- system:deskops
- topic:workflow
---

# deskops flow dibuja el ciclo con specIR

## Intent

La sección de deskops flow del manual de operación dice que el ciclo de vida se dibuja en BPMN con specIR a partir de las aristas del desk.
