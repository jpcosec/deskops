# Retiro de la suite vieja — inventario

Inventario de los 136 archivos `tests/test_*.py` de la suite vieja, fila por fila
(tarea «La suite vieja se retira a medida que cada módulo se muda a su capa»). La suite
nueva vive en `tests/core/`, `tests/ops/`, `tests/surfaces/` (reservada, E2),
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

Conteo: mantener 118, candidato 7,
implementacion 5, soporte 6.

Al retirar un archivo: borrar su fila de esta tabla en el mismo commit (la guarda
`test_retirement_inventory_covers_every_old_file` exige que la tabla y el directorio
coincidan exactamente) y, si su veredicto era `mantener`, nombrar en el commit el test
nuevo que lo reemplaza.

| Archivo | Capas que ejercita | Importado por | Veredicto | Condición de retiro |
|---|---|---|---|---|
| `tests/test_activation_rules.py` | core, operations, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_add_task_from_drawer.py` | — | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_adr_artifact.py` | core, operations, surfaces, ops | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_agents_md.py` | — | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_ascii_ids.py` | core, runtime, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_atom_citations.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_atom_folder_axis.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_atom_materialization.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_atom_reference_convention.py` | core, ops | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_atom_tags.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_atoms_cli.py` | surfaces | — | candidato (acceptance `test_acceptance_atoms_messages` (add/validate/delete de átomos)) | retirar tras verificar caso a caso que la aceptación prueba la misma capacidad |
| `tests/test_atoms_create_from_source.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_atoms_merge.py` | surfaces | — | candidato (acceptance `test_atoms_merge_keeps_the_source_as_a_redirect_stub`) | retirar tras verificar caso a caso que la aceptación prueba la misma capacidad |
| `tests/test_board_calc.py` | core, operations, surfaces | — | mantener | «El Board es una vista calculada»: dos sesiones sin tocar Board.md, la fase como campo de la tarea y la forma del JSON de `view board`; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_board_phases.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_board_portable_references.py` | operations, ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_bootstrap_declares_models.py` | ops | — | candidato (acceptance `test_bootstrap_registers_the_models_in_the_global_store` (el caso sin `store.yaml` no está cubierto: cubrirlo o aceptarlo antes de borrar)) | retirar tras verificar caso a caso que la aceptación prueba la misma capacidad |
| `tests/test_ci_integration.py` | — | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_cli.py` | core, ops, surfaces, runtime | `tests/test_message_cli.py` | soporte | mover antes los helpers que importan `tests/test_message_cli.py` |
| `tests/test_cli_contract.py` | runtime, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_cli_escape_hatches.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_cli_grammar.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_cli_help_examples.py` | operations, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_closeout.py` | surfaces, core, operations, runtime | `tests/test_closeout_atom_cites_file.py`, `tests/test_closeout_atomless.py`, `tests/test_closeout_declared_evidence.py` | soporte | mover antes los helpers que importan `tests/test_closeout_atom_cites_file.py`, `tests/test_closeout_atomless.py`, `tests/test_closeout_declared_evidence.py` |
| `tests/test_closeout_atom_cites_file.py` | — | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_closeout_atomless.py` | — | `tests/test_closeout_atom_cites_file.py` | soporte | mover antes los helpers que importan `tests/test_closeout_atom_cites_file.py` |
| `tests/test_closeout_declared_evidence.py` | core, operations | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_closeout_evidence_receipts.py` | core, operations | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_closeout_gates.py` | core, operations | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_closeout_resolved_by.py` | core, operations, surfaces | — | candidato (acceptance `test_closeout_resolved_by_closes_in_one_commit` (parcial)) | retirar tras verificar caso a caso que la aceptación prueba la misma capacidad |
| `tests/test_closeout_resolved_by_xrepo.py` | ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_closeout_rules.py` | core, operations | `tests/test_doctor_lost_receipts.py` | soporte | mover antes los helpers que importan `tests/test_doctor_lost_receipts.py` |
| `tests/test_closeout_skill_links.py` | operations | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_closeout_takes_edge.py` | core, operations, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_closeout_test_paths.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_command_registry.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_composition.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_config.py` | core, surfaces, runtime | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_desk_graph_declared.py` | core, ops | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_desk_graph_runs_target.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_desk_merge_driver.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_desk_migrate.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_desk_paths.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_desk_replace.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_desk_sync.py` | ops, surfaces, core, operations | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_diagram_projections.py` | — | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_dispatch.py` | runtime, operations | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_dispatch_paseo.py` | core, runtime | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_doc_readability.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_docs_recipes.py` | — | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_doctor_absolute_paths.py` | core, ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_doctor_alerts.py` | core, surfaces | `tests/test_doctor_lost_receipts.py`, `tests/test_task_files_of_other_repo.py` | soporte | mover antes los helpers que importan `tests/test_doctor_lost_receipts.py`, `tests/test_task_files_of_other_repo.py` |
| `tests/test_doctor_lost_receipts.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_doctor_model_registration.py` | core, ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_doctor_sldb_layout.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_doctor_unmodeled_surfaces.py` | ops, surfaces | `tests/test_doctor_alerts.py`, `tests/test_doctor_sldb_layout.py`, `tests/test_task_files_of_other_repo.py` | soporte | mover antes los helpers que importan `tests/test_doctor_alerts.py`, `tests/test_doctor_sldb_layout.py`, `tests/test_task_files_of_other_repo.py` |
| `tests/test_domain_tree.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_edit_one_field.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_edit_task_refreshes_board.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_edit_template_placeholder.py` | core, operations, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_extension_points.py` | core, operations, ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_fastmcp_client.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_federated_models.py` | ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_foreign_suites.py` | operations, testing | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_frontmatter_una_fuente.py` | core, runtime | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_gitignore_policy.py` | ops | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_global_store_isolation.py` | — | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_graph_checks.py` | ops | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_graph_cli.py` | ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_graph_declared_edges.py` | core, ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_graph_extract_docs.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_graph_extract_edges.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_graph_extract_sources.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_graph_missing_existing_files.py` | ops | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_graph_self_reflection.py` | ops | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_graph_snapshot.py` | ops | — | implementacion | fija bytes/hash de salida; se borra cuando `tests/surfaces` (E2) fije ese contrato (ver «Goldens» en `tests/README.md`) |
| `tests/test_graph_store_index_not_nodes.py` | core, ops | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_herdr_runtime.py` | runtime | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_inbox_promote_cli_gaps.py` | surfaces, core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_integrate.py` | core, runtime | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_issue_cli.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_kimun_packages.py` | — | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_large_doc_materialization.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_legacy_task_states.py` | core, operations, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_lifecycle_end_to_end.py` | operations | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_lifecycle_graph.py` | core, operations, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_lifecycle_seed_drift.py` | core, operations, ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_materialization_contract.py` | core, operations, ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_materialization_targets_outside_package.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_message_cli.py` | surfaces | — | candidato (acceptance `test_acceptance_atoms_messages` (send/list/ack)) | retirar tras verificar caso a caso que la aceptación prueba la misma capacidad |
| `tests/test_message_delivery.py` | core, runtime, surfaces | — | candidato (acceptance `test_acceptance_atoms_messages` (send/list/ack)) | retirar tras verificar caso a caso que la aceptación prueba la misma capacidad |
| `tests/test_message_ecosystem_registry.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_migrate_desk_stores.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_model_contract_snapshot.py` | ops | — | implementacion | fija bytes/hash de salida; se borra cuando `tests/surfaces` (E2) fije ese contrato (ver «Goldens» en `tests/README.md`) |
| `tests/test_model_templates.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_model_validators.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_operational.py` | core, operations | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_operator_manual.py` | — | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_output_goldens.py` | — | — | implementacion | fija bytes/hash de salida; se borra cuando `tests/surfaces` (E2) fije ese contrato (ver «Goldens» en `tests/README.md`) |
| `tests/test_package_declaration.py` | core, ops | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_packaging.py` | core, ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_promotion_nesting.py` | core, operations, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_queue.py` | — | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_queue_cli.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_reap_orphan_branch.py` | runtime | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_registry_robustness.py` | core, ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_repo_identity.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_resident_client.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_retire_cli.py` | surfaces, core, runtime | — | candidato (acceptance `test_closeout_retire_removes_a_legacy_task` (parcial)) | retirar tras verificar caso a caso que la aceptación prueba la misma capacidad |
| `tests/test_review_command.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_review_doc.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_review_record.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_role_materialization.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_role_runtime_artifacts.py` | core, runtime, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_runs_register.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_runtime_grouping.py` | runtime | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_runtime_initializer.py` | runtime | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_runtime_profiles.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_scaffold_golden.py` | core, surfaces | — | implementacion | fija bytes/hash de salida; se borra cuando `tests/surfaces` (E2) fije ese contrato (ver «Goldens» en `tests/README.md`) |
| `tests/test_scion_runtime.py` | core, runtime, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_skill_cli_drift.py` | — | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_specs.py` | core, operations, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_suite_memory.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_supervise.py` | runtime | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_tag_vocabulary.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_targeted_tests.py` | ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_task_files_of_other_repo.py` | ops, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_task_lifecycle_validator.py` | core, operations, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_task_policy_leaks.py` | core, ops | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_task_types.py` | core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_taskdoc_read_without_overlay.py` | core, operations | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_tracked_selector_resolution.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_transaction.py` | core, operations, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_view.py` | operations, surfaces, core | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_view_board_phases.py` | surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
| `tests/test_view_goldens.py` | surfaces | — | implementacion | fija bytes/hash de salida; se borra cuando `tests/surfaces` (E2) fije ese contrato (ver «Goldens» en `tests/README.md`) |
| `tests/test_where_pointers.py` | core, surfaces | — | mantener | única cobertura de su capacidad hoy; sin reemplazo en `core`/`ops`/`acceptance`/`surfaces` |
