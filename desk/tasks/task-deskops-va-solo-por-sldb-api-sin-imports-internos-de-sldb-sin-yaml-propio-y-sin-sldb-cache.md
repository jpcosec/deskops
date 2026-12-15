---
sldb:
  by: agent
  at: '2026-12-15T01:37:14Z'
  authority: generated
  via: create_document
id: task-deskops-va-solo-por-sldb-api-sin-imports-internos-de-sldb-sin-yaml-propio-y-sin-sldb-cache
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-deskops-sin-legacy-fuera-los-shims-de-la-raiz-graph-ui-migrado-y-la-suite-vieja-retirada
pills: []
files: []
pointers: []
task_type: task.refactor
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# deskops va solo por sldb.api: sin imports internos de sldb, sin YAML propio y sin .sldb_cache

## Rationale

_Explain why this task exists or the business driver behind it._

JP 2026-12-14: deskops tiene que ser un paquete sobre sldb sin más lógica propia que la necesaria. Medido tras E3: 43 imports a módulos internos de sldb (store.layout, store.io, core.exceptions, models.relation_doc, store.hashing, semantic_tags, graph_io, core.ast), 23 lecturas/escrituras YAML propias, 56 escrituras directas y derivados en .sldb_cache/ (ops/graph/paths.py).

## Goal

_Describe the concrete result this task must produce._

deskops importa de sldb solo sldb.api, lee y escribe documentos por las operaciones de sldb y no escribe derivados fuera del store; un test de arquitectura lo vigila.

## Scope

_State what is in scope and what is out of scope._

Entra: reemplazar imports internos por sldb.api; pedir a sldb por su inbox (deskops message send --to sldb --kind unclear) lo que sldb.api no exponga, sin workaround en deskops; llevar YAML/frontmatter propio a operaciones de sldb; mover los derivados de .sldb_cache/ al store/índice; test de arquitectura que prohíba from sldb.<interno>. Sale: escrituras legítimas propias (git del closeout), UI/MCP, refactors de complejidad.

## Implementation Path

_Outline the expected implementation route or affected surface._

Inventario con grep; reemplazo directo donde sldb.api ya exporta; notas al inbox de sldb por lo que falta y esperar su exposición; guarda de arquitectura al final.

## Validation

_List the checks required before this task can close._

- python -m pytest tests/arquitectura -q

## Done When

_Name the observable condition that makes the task complete._

grep 'from sldb\.\(store\|core\|cli\|models\)' deskops vacío; sin .sldb_cache en deskops/; test de arquitectura en verde; suite completa en verde.
