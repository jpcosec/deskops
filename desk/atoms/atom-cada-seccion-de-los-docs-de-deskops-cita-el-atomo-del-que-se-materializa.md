---
sldb:
  by: agent
  at: '2026-12-15T21:34:51Z'
  authority: generated
  via: create_document
id: atom-cada-seccion-de-los-docs-de-deskops-cita-el-atomo-del-que-se-materializa
title: Cada sección de los docs de deskops cita el átomo del que se materializa
five_wh_one_plus: how
tags:
- system:deskops
- topic:documentation
- topic:atoms
pointers: []
---

# Cada sección de los docs de deskops cita el átomo del que se materializa

## Answer

Los docs de deskops (README.md, docs/quickstart.md, docs/faq.md, docs/workflow-policy-reference.md, docs/operator-manual.md y docs/capas.md) son materializaciones de átomos: cada sección (cada encabezado ## o ###) cita al menos un átomo existente con una línea Átomo: <id> o un enlace a desk/atoms/<id>.md, y tests/arquitectura/test_docs_cite_atoms.py lo hace cumplir junto con que cada deskops <cmd> <sub> en bloques de código exista en el parser. Una regla sustantiva nueva primero es átomo (deskops add atom, una pregunta 5W1H por átomo) y después el doc la refleja; el doc nunca es la fuente de verdad por sí solo.
