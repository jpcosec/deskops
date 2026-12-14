# Retiro de la suite vieja — inventario

Inventario de los 79 archivos `tests/test_*.py` de la suite vieja, fila por fila
(tarea «La suite vieja se retira a medida que cada módulo se muda a su capa»). La suite
nueva vive en `tests/core/`, `tests/ops/`, `tests/runtime/`, `tests/operations/`,
`tests/surfaces/` (reservada, E2),
`tests/acceptance/` y `tests/arquitectura/`; ver `tests/README.md`.

Método: «Capas que ejercita» sale de los imports `deskops.*` de cada archivo;
«Importado por» de los imports `test_*` en todo `tests/`; «Veredicto» compara contra las
capacidades ya fijadas por `tests/acceptance/` (tabla en
`desk/drawer/plans/deskops-plugin-de-sldb/capacidades.md`) y por `tests/core`/`tests/ops`.

Veredictos:

- `mantener` — única cobertura de su capacidad hoy. Se retira cuando un test de la suite
  nueva fije la misma capacidad.
- `candidato` — la capacidad ya tiene test de aceptación; se retira tras verificar caso a
  caso que la aceptación la prueba igual (no se borra a ciegas).
- `implementacion` — fija implementación (goldens/hash byte a byte), no capacidad; se borra
  cuando la superficie correspondiente (E2) la reemplace.
- `soporte` — otros tests importan sus helpers; hay que mover esos helpers a un módulo de
  soporte (`tests/closeout_desk.py`, `tests/activation_receipts.py`, …) antes de retirarlo.
  La suite nueva no puede importar de la suite vieja: lo vigila
  `tests/arquitectura/test_suite_retirement.py`.

Primer paso ejecutado (este inventario): los helpers `_desk`/`_run`/`_git`/`_receipts` de
`tests/test_closeout_evidence_receipts.py` se movieron a `tests/closeout_desk.py`
(`receipt_desk`/`run_cli`/`git`/`evidence_receipts`) y `tests/core/test_escenarios.py`
dejó de importar del archivo viejo. Queda en `soporte` por `tests/test_closeout_rules.py`
hasta que esa familia se mude.

Segundo tramo, revisado contra las compuertas como RuleDoc, el Board calculado y las
dependencias inexistentes: los escenarios N1, N3, W4/N10 y N9 de
`tests/core/test_escenarios.py` y los N7/N11 del mismo archivo cubren esas capacidades
puntuales, pero `tests/test_closeout_rules.py` (soporte: lo importa
`tests/test_doctor_lost_receipts.py`), `tests/test_closeout_declared_evidence.py`,
`tests/test_task_types.py` y `tests/test_review_record.py` siguen siendo la única
cobertura del resto de sus cláusulas (siembra, subtipos, alertas, evidencia declarada,
registros de revisión), así que sin mudanza previa no se retiran. Sí se mudaron con su
cobertura intacta los archivos del Board calculado, `tests/test_activation_rules.py`
(compuertas de activación como RuleDoc, a `tests/ops/`) y, en su grupo, los de ops de este tramo.

Cuarto tramo (t153): los archivos `mantener` de una sola capa se mudan intactos a la
carpeta de su capa (consecuencia: la raíz baja de 124 a 120 con ops a 116 con runtime —`test_reap_orphan_branch.py` queda anotado sin mudar— a 114 con operations y a 102 con core —quedan anotados sin mudar los que el ban de
subprocesos de `tests/core` rompe (ver comentarios en sus filas)—; ver cada commit).

Quinto tramo (t155): los archivos sin capa (`—`) que prueban la CLI como caja negra
(subproceso `deskops ...`) se mudan intactos a `tests/acceptance/` (la raíz baja de 102
a 99) y los que vigilan documentos o la coherencia del repo a `tests/arquitectura/`
(la raíz baja a 92). `test_closeout_atom_cites_file.py` queda en la raíz anotado en su
fila: importa helpers de la suite vieja (`test_closeout.py`/`test_closeout_atomless.py`),
así que no calza en la suite nueva sin extraerlos antes.

Sexto tramo (t157): los archivos `mantener` de dos o más capas sin `surfaces` se mudan
intactos a la carpeta de su capa más alta (orden `operations` > `runtime` > `ops` >
`core`): con `operations`, cinco a `tests/operations/` (la raíz baja de 92 a 87); con
`runtime`, tres a `tests/runtime/` (baja a 84) y core+ops, cinco a `tests/ops/` (baja a
79). `test_closeout_declared_evidence.py` (core, operations) queda en la raíz anotado
en su fila: importa helpers de `tests/test_closeout.py` (suite vieja, soporte), así que
mudarlo a `tests/operations/` rompería la guarda de la suite nueva sin extraerlos antes.

Séptimo tramo (t159), primer paso: los helpers `_git`/`_make_repo`/`_write`/`_write_atom`/`_write_task`/`_write_board` de `tests/test_closeout.py` y `_cli` de `tests/test_closeout_atomless.py` se mudaron a `tests/closeout_desk.py` (`git`/`make_repo`/`write`/`write_atom`/`write_task`/`write_board`/`run_closeout_cli`) y todos sus importadores —los dos archivos viejos y `test_closeout_atom_cites_file.py`/`test_closeout_declared_evidence.py`— re-apuntaron al soporte, que los importa con alias `_…` sin cambiar sus cuerpos. `test_closeout.py` y `test_closeout_atomless.py` quedan sin importadores y pasan de `soporte` a `mantener`. Segundo paso: con los helpers ya en el soporte, `test_closeout_declared_evidence.py` (core, operations) se muda intacto a `tests/operations/` —raíz a `parents[2]`— y `test_closeout_atom_cites_file.py` (sin capa, CLI como caja negra) a `tests/acceptance/`; se borran sus filas (la raíz baja de 79 a 77).

Octavo tramo (t162): los siete archivos que quedaban anotados sin mudar porque el ban de
subprocesos de `tests/core` los rompía se mudan intactos, cada uno a la carpeta de lo que
ejercita: a `tests/ops/` los que verifican lo que la operación deja en un repo git real
(`test_materialization_targets_outside_package.py`, `test_message_ecosystem_registry.py`,
`test_migrate_desk_stores.py` —raíz a `parents[2]`—), a `tests/acceptance/` los de CLI como
caja negra (`test_review_record.py`, `test_task_types.py`, `test_queue_cli.py` —raíz a
`parents[2]`; el import de este último a `tests/acceptance/test_queue.py` no cambia—) y a
`tests/runtime/` `test_reap_orphan_branch.py`, que ejercita `dispatch.reap` de
`deskops.runtime` e importa la fixture `env` y helpers de `tests/operations/test_dispatch.py`
sin cambiar ese import (como ya hace `tests/runtime/test_dispatch_paseo.py`). Se borran sus
siete filas (la raíz baja de 77 a 70).

Noveno tramo (t175): salen los cuatro archivos viejos que no pasan por `surfaces`.
`test_closeout_atomless.py` (sin capa, CLI como caja negra en subproceso) se muda intacto
a `tests/acceptance/` y `test_closeout_rules.py` (core, operations; los helpers
`_desk`/`_run` que importaba `tests/test_doctor_lost_receipts.py` ya viven en
`tests/closeout_desk.py` como `receipt_desk`/`run_cli` —ese archivo viejo ya importaba
nombres inexistentes en origin/main y no se toca en esta corrida—) a
`tests/operations/`, su capa más alta; `test_graph_snapshot.py` (ops: construir, escribir
y leer el snapshot del grafo y sus rechazos) se muda intacto a `tests/ops/` —el golden
de `tests/fixtures/` pasa a `parents[1]`—. `test_model_contract_snapshot.py` se borra sin
mudanza: fijaba hashes byte a byte (además rancios desde la mudanza E1: los de
`InboxNoteDoc` y `RepositoryDoc` ya no coinciden con el fixture en origin/main); el
conjunto de modelos registrados lo fija `tests/ops/test_package_declaration.py`
(`test_the_declaration_is_the_package_as_data`, `test_install_package_arms_a_synthetic_store`)
y el hash de contrato como disparador de migración, `tests/ops/test_migrate_desk_stores.py`
(`test_changed_contract_plans_a_model_update_and_desk_update`,
`test_unchanged_contract_skips_the_model_update`, con `hash_model_contract` en vivo).
Se borran sus cuatro filas (la raíz baja de 70 a 66).

Conteo: mantener 11, candidato 0,
implementacion 3, soporte 2.

Al retirar un archivo: borrar su fila de esta tabla en el mismo commit (la guarda
`test_retirement_inventory_covers_every_old_file` exige que la tabla y el directorio
coincidan exactamente) y, si su veredicto era `mantener`, nombrar en el commit el test
nuevo que lo reemplaza.

| Archivo | Capas que ejercita | Importado por | Veredicto | Condición de retiro |
|---|---|---|---|---|
| `tests/test_cli.py` | core, ops, surfaces, runtime | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_closeout.py` | surfaces, core, operations, runtime | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces`. Los helpers que importaban `test_closeout_atom_cites_file.py`, `test_closeout_atomless.py` y `test_closeout_declared_evidence.py` se mudaron a `tests/closeout_desk.py` en t159 |
| `tests/test_desk_sync.py` | ops, surfaces, core, operations | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_domain_tree.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_inbox_promote_cli_gaps.py` | surfaces, core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_legacy_task_states.py` | core, operations, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_lifecycle_graph.py` | core, operations, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_output_goldens.py` | — | — | implementacion | fija bytes/hash de salida; se borra cuando `tests/surfaces` (E2) fije ese contrato (ver «Goldens» en `tests/README.md`) |
| `tests/test_review_command.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_scaffold_golden.py` | core, surfaces | — | implementacion | fija bytes/hash de salida; se borra cuando `tests/surfaces` (E2) fije ese contrato (ver «Goldens» en `tests/README.md`) |
| `tests/test_scion_runtime.py` | core, runtime, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_task_lifecycle_validator.py` | core, operations, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_view.py` | operations, surfaces, core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_view_goldens.py` | surfaces | — | implementacion | fija bytes/hash de salida; se borra cuando `tests/surfaces` (E2) fije ese contrato (ver «Goldens» en `tests/README.md`) |
