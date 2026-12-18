---
id: task
name: task
nodes: []
relations: []
direction: both
notation: ''
layout: {}
params:
- name: id
  required: true
  default: null
- name: needle
  required: true
  default: null
sections:
- key: board
  select:
    path_glob: desk/tasks/Board.md
  fields:
  - tasks
  - pills
  edges:
  - relation: tasks
    direction: out
    as: tasks
  - relation: pills
    direction: out
    as: pills
  joins:
  - over: self
    from_field: pills
    section: pills
    as: pill_docs
    unresolved: skip
    source: board
  group_by: ''
  group_order: []
  rules: []
  transitions: null
- key: task
  select:
    model: TaskDoc
    path_glob: desk/tasks/**/*.md
    where: id = {id}
  fields:
  - '*'
  edges:
  - relation: pills
    direction: out
    as: pills
  - relation: atoms
    direction: out
    as: atoms
  - relation: tasks
    direction: in
    as: boards
  computed:
  - name: owner
    tag_prefix: 'owner:'
  - name: host
    tag_prefix: 'host:'
  group_by: ''
  group_order: []
  rules: []
  transitions:
    from_field: current_node
    from_model: RitualDoc
    relation:
    - task_hands_to_testing
    - task_hands_to_closeout
    - task_returns_to_execution
    - task_completes
    gates: gates
  joins:
  - over: self
    from_field: pills__effective
    section: pills
    as: pill_docs
    unresolved: skip
    source: task
    also:
      section: board
      from_field: pills
      source: board
  - over: self
    from_field: atoms__effective
    section: atoms
    as: atom_docs
    unresolved: skip
- key: receipts
  select:
    model: ReviewDoc
    where: '{needle} in subject'
  fields:
  - id
  - kind
  - verdict
  - subject
  - subject__anchor_state
  - created_at
  - engine
  - actor
  - reason
  - summary
  - disposed_at
  - disposed_by
  edges: []
  group_by: ''
  group_order: []
  rules: []
  transitions: null
- key: rituals
  select:
    model: RitualDoc
  fields:
  - next_actions
  - steps
  - advance_when
  edges: []
  group_by: ''
  group_order: []
  rules: []
  transitions: null
- key: pills
  select:
    model: PillDoc
  fields:
  - id
  - title
  - what
  - when
  - how_not
  edges: []
  group_by: ''
  group_order: []
  rules: []
  transitions: null
- key: atoms
  select:
    model: AtomDoc
  fields:
  - id
  - title
  - five_wh_one_plus
  - answer
  edges: []
  group_by: ''
  group_order: []
  rules: []
  transitions: null
---

# Tarea del desk

## Description

Una tarea por id con sus campos (contrato de docs/deskops-ui.md, vista task).
