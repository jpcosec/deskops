---
id: inbox
name: inbox
sections:
- key: notes
  select:
    model: InboxNoteDoc
    path_glob: desk/inbox/*.md
  fields:
  - kind
  - title
  - sender_project
  - target_project
  - status
  - acknowledged_by
  - acknowledged_at
  - body
  computed:
  - name: acknowledged
    expr: 'status = "closed"'
---

# Inbox del desk

## Description

Las notas del inbox (`desk/inbox/`), trackeadas como InboxNoteDoc al escribirse. deskops view inbox la proyecta al contrato de docs/deskops-ui.md; la revisión de cada nota (sha256 de sus bytes) es la guarda de sus acciones.
