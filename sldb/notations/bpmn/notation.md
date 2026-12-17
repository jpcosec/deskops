---
id: bpmn
name: bpmn
diagram_type: activity
level: types
projection: all
layout:
  kind: partition-lanes
  by: partition
  direction: LR
markers: []
encodings: []
glyphs:
- GlyphDoc:bpmn.start-event
- GlyphDoc:bpmn.end-event
- GlyphDoc:bpmn.timer-event
- GlyphDoc:bpmn.message-event
- GlyphDoc:bpmn.decision-gateway
- GlyphDoc:bpmn.merge-gateway
- GlyphDoc:bpmn.user-task
- GlyphDoc:bpmn.service-task
- GlyphDoc:bpmn.manual-task
- GlyphDoc:bpmn.send-task
- GlyphDoc:bpmn.receive-task
- GlyphDoc:bpmn.script-task
- GlyphDoc:bpmn.task
links:
- LinkDoc:bpmn.sequence-flow
- LinkDoc:bpmn.branch-flow
palette: PaletteDoc:default
standard:
  name: BPMN
  version: '2.0'
---

# BPMN process

## Description