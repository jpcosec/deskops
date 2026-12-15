---
sldb:
  by: agent
  at: '2026-12-15T21:35:22Z'
  authority: generated
  via: create_document
id: atom-la-forma-de-cada-artefacto-la-declara-su-modelo-y-el-registro-genera-add-edit-list-show
title: La forma de cada artefacto la declara su modelo y el registro genera add edit
  list show
five_wh_one_plus: where
tags:
- system:deskops
- topic:architecture
- topic:models
- topic:cli
pointers: []
---

# La forma de cada artefacto la declara su modelo y el registro genera add edit list show

## Answer

El vocabulario de esquema de cada artefacto del desk (id_pattern, status_default, tags y campos) vive como atributos y campos de su modelo en deskops/core/models/, no en YAML bajo deskops/spec/ (esa ruta no existe) ni en documentos de campos del desk. Las familias deskops add|edit|list|show se generan desde el registro de artefactos que deskops/core/doc_access.py expone (ARTIFACT_SUBJECTS, ARTIFACT_MODELS, ARTIFACT_PATHS) y deskops/operations.py es hoy el paquete deskops/operations/ con la fachada DeskopsOperations, no un módulo operations.py. Al agregar un sujeto al registro, el parser genera sus subcomandos en add/edit/list/show y sus flags en el mismo cambio.
