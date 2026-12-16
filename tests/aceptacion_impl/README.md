# Suite de aceptación independiente de la implementación (R1)

Prueba deskops **solo por su CLI**: cada test corre el comando como proceso
(`python -m deskops` o `python -m deskops2`), con HOME en un temporal, y mira la salida,
los archivos del desk y git. Ningún `test_*.py` importa `deskops` (verificable con
`grep -lE '^(from|import) deskops' tests/aceptacion_impl/test_*.py`).

- `DESKOPS_IMPL=viejo` (default): corre `python -m deskops`.
- `DESKOPS_IMPL=nuevo`: corre `python -m deskops2`; como el paquete todavía no existe, la
  suite entera se salta con un motivo claro, sin fallar. Cuando `deskops2` exista, corre
  contra él sin cambios.

El fixture `desk` (en `conftest.py`) crea el template una vez por sesión con `<impl> init`
en subproceso y por test entrega una copia en un repo git temporal con un commit semilla;
`run(*argv)` ejecuta el CLI elegido ahí dentro. Este conftest además anula los fixtures
autouse homónimos de `tests/conftest.py`, que importan el paquete en proceso.

Correr: `DESKOPS_IMPL=viejo python -m pytest -q -n 4 --timeout 300 tests/aceptacion_impl`
(~5 min en esta máquina: cada llamada al CLI es un proceso).

## xfail conocidos (bug real del paquete viejo)

| Test | Motivo |
|---|---|
| `test_spec_reconstruccion.py::test_create_without_goal_is_refused` | `strict`: el paquete viejo crea una tarea sin `--goal` (sección Goal vacía) aunque `modelo.md` lo declara obligatorio. |

## Cobertura por sección de la especificación

_tests_ = archivos de esta suite. «Sin test» dice por qué.

### modelo.md

| Sección | Tests |
|---|---|
| Convenciones (`id`, `tags` con namespace, `pointers`) | `test_tag_namespace_hint.py`; `test_spec_reconstruccion.py::test_create_with_undeclared_tag_namespace_writes_nothing`. Los `pointers` como tales no tienen test: los originales (`test_where_pointers.py`) importan los modelos. |
| §1 Tarea | `test_acceptance_tasks.py` (add/edit/bind/next/advance), `test_edit_one_field.py` (no siembra; campos del ciclo intocables por edit), `test_spec_reconstruccion.py` (validaciones al crear) |
| §1 Tipos de tarea (compuertas de activación/cierre) | `test_spec_reconstruccion.py` (code: preflight+bundle; docs: preflight de motor; decision: owner), `test_acceptance_tasks.py::test_advance_moves_the_task_to_testing` (external). **Sin test directo:** debug (reproduction), refactor (goldens), aggregate (dependencias cerradas): sus originales son internos (`tests/ops/test_activation_rules.py`, `test_task_types.py` importa `deskops.core`). |
| §1 Board | `test_acceptance_review_views.py::test_view_board_lists_the_task`. Las fases del board no tienen test (el original importa `deskops.surfaces`). |
| §1 Rito y paso | Indirecto: `next` lee `next_actions`/`advance_when` del rito (`test_spec_reconstruccion.py::test_next_shows_the_gate_without_mutating`). `add ritual`/`add step`/`show ritual` sin test portado. |
| §2 Pill | `test_acceptance_tasks.py::test_bind_pill_records_the_pill_on_the_task`; `add pill` en `test_atoms_create_from_source.py`. |
| §2 Átomo | `test_acceptance_atoms_messages.py` (add/validate/merge/delete, conv refs, retirements), `test_atoms_create_from_source.py` (desde pill/grafo/diagrama). Reorganizar por eje de tags (`test_atom_folder_axis.py` original) no se portó: importa `sldb.store.io` y el CLI en proceso. |
| §2 ADR | **Sin test.** El original (`tests/operations/test_adr_artifact.py`) importa internos; la regla `rule-adr-owner-receipt` no quedó cubierta por CLI. |
| §2 Protoátomo y cruce | **Sin test.** `atoms proto/crossroad/tree/type` no tenían test de caja negra. |
| §2 Contrato de materialización | **Sin test** (mismo motivo: solo tests internos). |
| §2 FAQ | **Sin test** (`faq`/`add faq-doc` sin test de caja negra previo). |
| §3 Recibo de revisión | `test_acceptance_review_views.py` (preflight/node/dispose), `test_spec_reconstruccion.py` (record humano/owner, intacto vs. cambiado, `review status` stale). `review doc` sin portar: el original importa `deskops.core.models`. |
| §3 Run | `test_runs_register.py` (register/list, índice versionado, vista agents). |
| §3 Rol y perfil de runtime | **Sin test.** El original importa `deskops.core.materializers` y los modelos. |
| §4 Nota del inbox | `test_acceptance_atoms_messages.py` (send/list/ack), `test_message_send_git.py` (entrega por git). |
| §4 Repositorio | **Sin test.** `test_repo_identity.py` importa `deskops.core.identity` y modelos. |
| §5 Lo que no es documento | Cajón: `test_add_task_from_drawer.py`, `test_acceptance_atoms_messages.py::test_drawer_remove_deletes_the_entry`. Issues: `test_issue_cli.py`. Índice de runs: `test_runs_register.py`. Config: **sin test directo** de `config set` (solo el scaffold de `init`). |

### ciclo-de-vida.md

| Sección | Tests |
|---|---|
| Nodos y transiciones | `test_spec_reconstruccion.py` (bloqueos, vuelta atrás con motivo), `test_acceptance_tasks.py` (advance). `resolved-by`: `test_acceptance_tasks.py::test_closeout_resolved_by_closes_in_one_commit`. `legacy-resolved`: fuera de la reescritura. |
| Activación | `test_spec_reconstruccion.py::test_activation_*` (incl. dependencia no cerrada y recibo humano). |
| Cierre y evidencia | `test_spec_reconstruccion.py` (verify «declaró X; encontré Y», commit sin verify bloqueado, trailers, supersede), `test_acceptance_tasks.py` (verify/commit/supersede/resolved-by), `test_cierre_retira_recibos_de_tareas_cerradas.py` (el cierre siguiente retira los recibos de tareas ya cerradas; git los conserva, decisión de JP 2026-12-13). `retire` fuera (legado). La evidencia `tests`/`atom` de una tarea de código no se ejercita de punta a punta; `commit`/`document`/`external` sí (docs/external). |
| Consistencia | `test_edit_one_field.py::test_edit_task_cannot_change_lifecycle_fields`, `test_spec_reconstruccion.py` (estados tras cada movimiento). |
| Fases y board | Solo `view board` (arriba). El pase de fase (commit de fase, reconciliación de pills) es un ritual manual: no hay comando que probar. |
| Revisión en frío | `test_acceptance_review_views.py` (preflight/node con `pi` falso), `test_spec_reconstruccion.py` (bundle). |

### operaciones.md (salvo despacho)

| Sección | Tests |
|---|---|
| Orientarse | `test_acceptance_tasks.py` (next), `test_acceptance_review_views.py` (view board/drawer/inbox), `test_spec_reconstruccion.py::test_task_view_revision_is_stable_and_changes_with_the_task`. `owner` (ecosistema) sin test. `list`/`show` por tipo: ejercitados vía `sldb_find`/`view` en varios; sin un test dedicado por tipo. |
| Crear y editar | `test_acceptance_tasks.py`, `test_atoms_create_from_source.py`, `test_tag_namespace_hint.py`, `test_spec_reconstruccion.py` (transacción al crear). `config set`, `desk replace`, `add` de board/faq/materialization/repository/role/runtime-profile/inbox-note sin test dedicado. |
| Mover una tarea | `test_spec_reconstruccion.py` (advance y --back). |
| Revisar | Arriba (§3 Recibo). `review status`: `test_spec_reconstruccion.py`. |
| Cerrar e integrar | Cierre: arriba. `integrate`: fuera de la suite por decisión del brief (sale de deskops); el test de `integrate --dry-run` de `test_acceptance_review_views.py` no se portó. `drawer remove` e `issue close`: `test_acceptance_atoms_messages.py`, `test_issue_cli.py`. |
| Despachar agentes | **Fuera** (brief): dispatch prompt y reap no se portaron. Sí quedó `runs register/list` (`test_runs_register.py`), que es registro, no despacho. |
| Mensajería entre repos | `test_acceptance_atoms_messages.py`, `test_message_send_git.py`. `message wake` sin test (depende de la identidad/config de la máquina). `promote inbox-to-drawer-task`: fuera (legado); su test no se portó y `test_drawer_remove_*` ahora llega al cajón vía `closeout defer`. |
| Cola de trabajos | **Fuera** (brief): `test_queue.py`/`test_queue_cli.py` no se portaron. |
| Ecosistema de repos | **Sin test** (`repo register/remove/whoami`): los originales importan internos. |
| Salud y mantenimiento | `test_acceptance_init_bootstrap.py` (init/bootstrap), `test_desk_merge_driver.py` (driver + `desk update --apply` idempotente), `test_doctor_*` vía `test_acceptance_review_views.py::test_doctor_reports_a_fresh_desk_healthy`, `test_global_store_isolation.py`. `desk migrate` fuera (migraciones), `graph build/missing/neighbors/reflect`, `tags migrate` y `test targeted` sin test de caja negra portado. |

### formato.md

| Sección | Tests |
|---|---|
| §1 Estructura de carpetas | `test_acceptance_init_bootstrap.py::test_init_scaffolds_a_working_desk`, `test_desk_merge_driver.py`. |
| §2 Documento | Indirecto en todo `test_acceptance_tasks.py`/`test_tag_namespace_hint.py` (se lee el `.md` tras escribir). Sin un test de ida y vuelta dedicado por tipo. |
| §3 Reglas | Los mensajes nombran la regla (`rule-activation-task-docs` en `test_spec_reconstruccion.py`). El lenguaje de predicados como tal es de sldb: fuera. |
| §4 Hashes y recibos intactos | `test_spec_reconstruccion.py::test_receipt_stops_being_intact_when_the_contract_changes`, `::test_non_contract_change_keeps_the_receipt_intact`, `::test_review_status_reports_the_stale_receipt_without_a_model`. |
| §5 Revisión en frío | `test_acceptance_review_views.py` (attempt/recibo con `pi` falso). |
| §6 Commits del sistema | `test_spec_reconstruccion.py::test_closeout_commit_trailers_and_only_its_own_files`, `test_acceptance_tasks.py` (trailers de commit/supersede/resolved-by). |
| §7 Despacho | **Fuera** (brief). |
| §8 Configuración | Solo indirecto (defaults al inicializar). `config set` validado: sin test. |
| §9 Tags sembrados | `test_tag_namespace_hint.py::test_declared_namespace_tags_are_accepted_on_create` (+ el scaffold de init). |
| §10 Otros formatos | Issues en sus tres formatos: `test_issue_cli.py`. Selectores: `test_add_task_from_drawer.py` (ambiguo/desconocido). `revision`: `test_spec_reconstruccion.py` (vista task; la sha256 de la nota del inbox no tiene test dedicado). Citas desde código: **sin test** (el original usa un helper con internos). Skill generada: sin test. |
| §11 Reglas sembradas | Activación code/docs/decision y cierre docs: `test_spec_reconstruccion.py`. Resto de compuertas por tipo: ver «Tipos de tarea» en modelo. |
| §12 Cola, notas, fases y registro | Cola: fuera. Notas: `test_message_send_git.py`. Fases y registro: sin test. |
| §13 Lo que la reconstrucción decide sola | Propiedades sí exigibles por CLI: intacto/no-intacto (`test_spec_reconstruccion.py`) y «un recibo nuevo nunca pisa uno anterior» (implícito en `test_activation_docs_requires_a_non_human_engine_receipt`, que crea el `-2`). |

### superficies.md

| Sección | Tests |
|---|---|
| §1 CLI | Códigos de salida y stderr con arreglo en toda la suite; texto y JSON en `test_spec_reconstruccion.py` (verify) y `test_runs_register.py`. La gramática derivada del registro (`test_cli_grammar.py`, `test_command_registry.py`) no se portó: importa el registro interno; queda como contrato interno de R3. |
| §2 MCP | **Fuera de esta suite** (es por CLI): `test_fastmcp_client.py` y `test_mcp_operations.py` no se portaron; el MCP se regenera desde la declaración de operaciones (R3). |
| §3 Vistas para una UI | `test_acceptance_review_views.py` (board/drawer/inbox), `test_spec_reconstruccion.py` (task + `revision`/`contract`), `test_runs_register.py` (agents). Workers vivos de Herdr: sin test (depende de la máquina). |
| §4 Skill para agentes | Sin test: la skill se genera desde el CLI (cubierto del lado viejo por `test_skill_cli_drift.py`, que lee el repo, no la implementación). |
| §5 Carpetas del repo | Implícito: la suite lee el desk en disco. |

## Qué se portó y qué no, y por qué

Portados (reescritos como proceso cuando usaban `main()` en proceso o `capsys`):
los de caja negra puros de `tests/acceptance/` (`test_acceptance_tasks`,
`test_acceptance_atoms_messages`, `test_acceptance_review_views`,
`test_acceptance_init_bootstrap`, `test_add_task_from_drawer`,
`test_global_store_isolation`), los que solo importaban `surfaces.cli.main`
(`test_tag_namespace_hint`, `test_edit_one_field`, `test_desk_merge_driver`,
`test_issue_cli`, `test_atoms_create_from_source`, `test_runs_register` —este último
cambiando `agents_view()` por la vista `agents` del CLI) y `tests/ops/test_message_send_git.py`.

No portados, por categoría:

- **Responsabilidades que salen de deskops** (brief): despacho/reap/integrate/runtime,
  cola (`test_queue*`), migraciones (`test_desk_migrate.py`,
  `test_migrate_*`), legado (`closeout retire`/`legacy-resolved`, `promote
  inbox-to-drawer-task`, alias deprecados como `status`/`atoms list`).
- **Importan internos y sus helpers también** (`tests/closeout_desk.py`,
  `tests/view_desk.py`, `tests/doctor_desk.py`, `tests/cli_in_process.py`):
  la mayoría de `tests/ops`, `tests/core`, `tests/operations`, `tests/surfaces` y
  varios de `tests/acceptance` (`test_task_types`, `test_review_record`,
  `test_review_doc`, `test_closeout_atomless`, `test_doctor_*`, `test_where_pointers`,
  `test_tracked_selector_resolution`, `test_tag_vocabulary`, `test_role_materialization`,
  `test_repo_identity`, `test_atom_folder_axis`, `test_cli_contract`,
  `test_cli_help_examples`). De esos se escribió test nuevo por CLI solo para los
  comportamientos que la especificación nombra (`test_spec_reconstruccion.py`).
- **`tests/arquitectura/`**: prueban el repo (docs, AGENTS.md, layout), no el
  comportamiento de la implementación; correrían igual contra deskops2 sin decir nada de él.
- **`test_resident_client.py`**: prueba el cliente residente de sldb, no el CLI de deskops.
- **`test_fastmcp_client.py` / `test_mcp_operations.py` / `test_mcp_cli_contract.py`**:
  superficie MCP, fuera de una suite «solo por su CLI»; se regenera en R3.
- **`test_e2e_agent/`**: escenarios con agentes reales; no es una suite de CLI.
