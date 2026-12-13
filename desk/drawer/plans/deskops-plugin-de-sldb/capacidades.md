# Capacidades del CLI de deskops: inventario y red de aceptación

Fecha: 2026-12-13. Inventario desde `deskops/cli/registry.py` (rama `ember/cli-acceptance`
sobre `origin/main`): una fila por capacidad, con su efecto observable y el test de
aceptación de caja negra que la fija. Los tests corren `deskops` como subproceso contra un
desk temporal con git (`tests/acceptance/`, fixture en `tests/acceptance/conftest.py`) y
asertan sobre el efecto —documentos en el store vía `sldb find --format json`, archivos y
`git log --format=%B`—, no sobre el texto de salida ni sobre la implementación. Quedan
fuera, por decisión de la tarea que crea esta red: los goldens de `--help`, los tests de
implementación y `atoms split` (se retira).

Corrigen el inventario: no existe el verbo `atoms add`; el alta de un átomo es
`deskops add atom`. La lista «mínima» de la tarea se cubre fila a fila abajo.

| Capacidad (verbo) | Efecto observable | Test |
|---|---|---|
| `init` | Scaffold de `desk/` (config, lifecycle) y store local `.sldb/store.yaml`; el desk creado acepta un `add task` enseguida | `tests/acceptance/test_acceptance_init_bootstrap.py::test_init_scaffolds_a_working_desk` |
| `bootstrap` | Store global `~/.sldb` con los modelos deskops (`TaskDoc`…) declarados en su `store.yaml` | `tests/acceptance/test_acceptance_init_bootstrap.py::test_bootstrap_registers_the_models_in_the_global_store` |
| `add task` | Bundle `desk/tasks/<id>.md` creado y ruteado en `Board.md`; localizable por `sldb find` | `tests/acceptance/test_acceptance_tasks.py::test_add_task_creates_the_bundle_on_the_board` |
| `edit task` | El campo editado queda escrito en el documento de la tarea | `tests/acceptance/test_acceptance_tasks.py::test_edit_task_updates_one_field` |
| `next <tarea>` | Nombra la tarea y no muta su archivo | `tests/acceptance/test_acceptance_tasks.py::test_next_reports_without_mutating` |
| `advance task` | `current_node`/`status` avanzan por la arista (`ritual-execution` → `ritual-testing`) con recibo preflight aceptado | `tests/acceptance/test_acceptance_tasks.py::test_advance_moves_the_task_to_testing` |
| `bind pill` | La pill queda en la lista `pills` de la tarea; la pill existe en el store | `tests/acceptance/test_acceptance_tasks.py::test_bind_pill_records_the_pill_on_the_task` |
| `closeout verify` | Informe `ok` y un recibo de evidencia por tipo en `desk/reviews/<tarea>/` (ReviewDoc en el store) | `tests/acceptance/test_acceptance_tasks.py::test_closeout_verify_writes_the_evidence_receipt` |
| `closeout commit` | Un commit de cierre con trailers `Task-Id`/`Closeout-Mode: manual`; la tarea sale del Board y su archivo desaparece | `tests/acceptance/test_acceptance_tasks.py::test_closeout_commit_closes_with_a_trailers_commit` |
| `closeout supersede` | Un solo commit `[skip ci]` con `Closeout-Mode: superseded`, razón y refs; la tarea desaparece | `tests/acceptance/test_acceptance_tasks.py::test_closeout_supersede_closes_in_one_commit` |
| `closeout resolved-by` | Un solo commit con `Closeout-Mode: resolved-by` y refs; la tarea desaparece | `tests/acceptance/test_acceptance_tasks.py::test_closeout_resolved_by_closes_in_one_commit` |
| `closeout retire` | Un commit con `Closeout-Mode: legacy-resolved`; la tarea legada sale del Board y su archivo desaparece | `tests/acceptance/test_acceptance_tasks.py::test_closeout_retire_removes_a_legacy_task` |
| `add atom` | Átomo creado y trackeado en `desk/atoms/` con su respuesta | `tests/acceptance/test_acceptance_atoms_messages.py::test_add_atom_creates_a_tracked_atom` |
| `atoms validate` | El átomo válido se reporta válido y no se toca | `tests/acceptance/test_acceptance_atoms_messages.py::test_atoms_validate_accepts_a_well_formed_atom` |
| `atoms merge` | El origen queda como stub de redirección al destino; el destino conserva su respuesta | `tests/acceptance/test_acceptance_atoms_messages.py::test_atoms_merge_keeps_the_source_as_a_redirect_stub` |
| `atoms delete` | El archivo del átomo desaparece y sale del índice del store | `tests/acceptance/test_acceptance_atoms_messages.py::test_atoms_delete_removes_the_atom` |
| `message send` | Nota entregada y trackeada en `desk/inbox/` de la propia identidad | `tests/acceptance/test_acceptance_atoms_messages.py::test_message_send_delivers_a_tracked_inbox_note` |
| `message list` | La nota recibida aparece listada con su título | `tests/acceptance/test_acceptance_atoms_messages.py::test_message_list_shows_the_received_note` |
| `message ack` | La nota queda `closed` con `ack_reason` registrado | `tests/acceptance/test_acceptance_atoms_messages.py::test_message_ack_closes_the_note_with_its_reason` |
| `promote inbox-to-drawer-task` (inbox → drawer) | La nota sale del inbox y aparece el candidato en `desk/drawer/tasks/` | `tests/acceptance/test_acceptance_atoms_messages.py::test_promote_inbox_note_creates_a_drawer_candidate` |
| `drawer remove` | La entrada del drawer desaparece de disco | `tests/acceptance/test_acceptance_atoms_messages.py::test_drawer_remove_deletes_the_entry` |
| `review preflight` | Evidencia del intento (`manifest.json`) y ReviewDoc `review-<tarea>-preflight-1` en el store | `tests/acceptance/test_acceptance_review_views.py::test_review_preflight_writes_attempt_and_receipt` |
| `review node` | Un ReviewDoc de nodo por nodo del `dag.yaml` bajo `desk/reviews/` | `tests/acceptance/test_acceptance_review_views.py::test_review_node_writes_one_receipt_per_node` |
| `review dispose` | El veredicto aceptado queda escrito en el recibo | `tests/acceptance/test_acceptance_review_views.py::test_review_dispose_writes_the_verdict_on_the_receipt` |
| `doctor` | Un desk recién inicializado se reporta sano (exit 0, con alertas a lo sumo) | `tests/acceptance/test_acceptance_review_views.py::test_doctor_reports_a_fresh_desk_healthy` |
| `dispatch start --only-prompt` | `prompt.md` escrito para la tarea, sin lanzar agente ni dejar `run.md` | `tests/acceptance/test_acceptance_review_views.py::test_dispatch_only_prompt_writes_the_prompt_without_launching` |
| `integrate` | Los gates corren en una copia limpia y `--dry-run` imprime ambos pushes sin tocar el remoto | `tests/acceptance/test_acceptance_review_views.py::test_integrate_dry_run_runs_the_gates_and_pushes_nothing` |
| `view board` | La tarea creada aparece como tarjeta en su columna del tablero (json) | `tests/acceptance/test_acceptance_review_views.py::test_view_board_lists_the_task` |
| `view inbox` | La nota recibida aparece en la vista del inbox (json) | `tests/acceptance/test_acceptance_review_views.py::test_view_inbox_lists_the_note` |
| `view drawer` | La tarea diferida aparece en la vista del drawer (json) | `tests/acceptance/test_acceptance_review_views.py::test_view_drawer_lists_the_deferred_task` |

## Notas de cobertura

- `closeout retire` exige un estado legado (`status: resolved`, sin historia) que ninguna
  ruta actual del CLI produce (`edit task status` lo prohíbe; `closeout defer` mueve la
  tarea al drawer, donde `retire` no la encuentra). Su test escribe ese archivo legado y
  lo commitea como arreglo —el estado de un desk viejo—, y ejercita `retire` contra él.
- `review preflight|node` se ejercitan con un `pi` falso primero en `PATH` (fixture
  `fake_pi_env`): el efecto bajo prueba es el recibo y la evidencia del intento, no la
  calidad del modelo.
- `atoms split` no tiene fila: se retira (fuera de alcance de esta tarea).
- Sin `xfail`: ningún hallazgo de `diagnostico.md` (W3, N1…) se reprodujo como fallo de
  estas capacidades; donde una capacidad estaba bloqueada por configuración (dispatch e
  integrate exigen su campo en `desk/config.json`), el test la escribe como arreglo.

## Validación

- `python -m pytest -q tests/acceptance` en verde (paso separado y previo a la suite
  completa en `.github/workflows/tests.yml`, que excluye este directorio con `--ignore`).
- Cada fila de la tabla nombra un test que existe: verificado contando las filas contra
  `pytest --collect-only -q tests/acceptance`.
