---
id: drawer
name: drawer
sections:
- key: tasks
  select:
    model: TaskDoc
    path_glob: desk/drawer/tasks/*.md
  fields:
  - id
  - title
  - status
---

# Drawer del desk

## Description

Los candidatos a tarea del drawer (`desk/drawer/tasks/`), trackeados como TaskDoc con el prefijo `drawer-` (el glob del paquete con `name_prefix`), para no chocar con la tarea que se escribe desde ellos. deskops view drawer la proyecta al contrato de docs/deskops-ui.md.
