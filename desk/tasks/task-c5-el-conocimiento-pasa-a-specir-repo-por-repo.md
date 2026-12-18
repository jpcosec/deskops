---
sldb:
  by: agent
  at: '2026-12-18T06:42:46Z'
  authority: generated
  via: save_document_payload
id: task-c5-el-conocimiento-pasa-a-specir-repo-por-repo
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references:
- specir/desk/drawer/plans/modelo-coherente/m3-clases-propuestas.md
- 'Bloqueada 18-12: JP decide entre (a) los cinco modelos quedan en deskops hasta
  que M3 los mude a kimun o (b) mudanza transitoria al paquete specir. deskops prefiere
  (a).'
- 'En espera de M7 de specIR (18-12): la mudanza real va después de M3 y M5. Entonces
  specIR confirma en kimun, deskops borra los 147 átomos mudados, deja los 101 de
  proceso como pills y revisa aparte los 15 no mudados. Hasta entonces desk/atoms
  no se toca.'
depends_on:
- task-c4-modelos-en-tres-clases-tipos-declarados-y-borrado-declarado
pills: []
files: []
pointers: []
task_type: task.refactor
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/cambio-del-repo/README.md
---

# C5: el conocimiento pasa a specIR, repo por repo

## Rationale

_Explain why this task exists or the business driver behind it._

Decisión de JP (2026-12-16): specIR es dueño del conocimiento estable (átomos, ADR, protoátomos, crossroads, materializaciones) y deskops queda como workflow.

## Goal

_Describe the concrete result this task must produce._

Los modelos AtomDoc, AtomAdrDoc, ProtoAtomDoc, CrossroadDoc y MaterializationContractDoc viven en el paquete specir y no en deskops; los stores que los usan apuntan a specir.

## Scope

_State what is in scope and what is out of scope._

Dentro: mover esos cinco modelos a specir; en deskops dejar alias de import temporales; migrar los stores de deskops, sldb, specir y UIs/graph_ui (rutas hermanas en /home/jp/proyectos/SLDB_1) y el de mepu (su ruta sale de `deskops repo list`); un MIGRATE.md en la raíz de cada repo con los pasos que siguió; al final borrar los alias. No se migran los átomos clasificados como 'describe código' en docs/reconstruccion/spec-recuperado.md sección 1: se borran. Precondición: el inbox de specir tiene respondida la nota 'Spec de las responsabilidades que pasan de deskops a specIR'; si no, bloqueada.

## Implementation Path

_Outline the expected implementation route or affected surface._

["Verificar la precondición en specir/desk/inbox", "specir declara los cinco modelos con los mismos campos", "Alias en deskops y migración store por store, un commit y un MIGRATE.md por repo", "Borrar los átomos 'describe código'", "Borrar los alias"]

## Validation

_List the checks required before this task can close._

- python -m pytest -q -n 2 tests/aceptacion
- sldb stores check --store .sldb

## Done When

_Name the observable condition that makes the task complete._

grep de 'class AtomDoc' en deskops no encuentra nada; sldb stores check pasa sin errores nuevos en los cinco stores; cada uno de los cinco repos tiene su MIGRATE.md commiteado.
