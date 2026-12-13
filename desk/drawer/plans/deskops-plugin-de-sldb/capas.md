# Mapa de capas: cada módulo de deskops/ y su paquete
Fecha: 2026-12-13. Reemplaza al mapa del 2026-11-25 (base `bf4dd510`). Esta versión no mueve código: pone al día la asignación y la resolución de cada import que cruza capas para que E1 pueda ejecutarse moviendo.
## Medición (2026-12-13, sobre `aacaf0ff742fc0bbb4b6ae52f5f8652adef4cccf`)
- Método: `grimp` 3.21 (`grimp.build_graph("deskops")`, aristas directas con `find_modules_directly_imported_by`) para el grafo; AST de Python (`ast`) para líneas por archivo y para localizar `import subprocess`. No se midió a ojo.
- Universo: 133 módulos `.py` en `deskops/` (incluidos `__init__.py`), 380 aristas directas internas.
- Módulos y líneas por capa **propuesta** (sin partir closure/review): core 64 módulos/11188 líneas, mixto 2 módulos/3883 líneas, operations 2 módulos/747 líneas, ops 16 módulos/3772 líneas, raíz 2 módulos/7 líneas, runtime 11 módulos/3996 líneas, surfaces 34 módulos/7831 líneas, testing 2 módulos/87 líneas.
- Con la matriz de permitidos de abajo, quedan **124 aristas directas que cruzan capas** (estrictas). Desglose por par de capas origen→destino: `core`→`operations`: 2, `core`→`ops`: 7, `core`→`runtime`: 2, `core`→`surfaces`: 1, `operations`→`mixto`: 1, `operations`→`surfaces`: 2, `ops`→`mixto`: 1, `runtime`→`operations`: 2, `runtime`→`ops`: 1, `runtime`→`surfaces`: 2, `surfaces`→`core`: 69, `surfaces`→`mixto`: 2, `surfaces`→`ops`: 23, `surfaces`→`runtime`: 9.
- De las surfaces→core, una parte es de tipos/datos que el contrato ya tolera (`models/*`, `errors`, `config`, `paths`, `about`, `project_identity`, `doc_readability`: ver R8-tipos en el apéndice). El resto es lógica (`doc_access`, `lifecycle`, `services.*`, `domain_tree`, `materializers/*`) y debe bajar a `operations` (R8).
- `subprocess` (import real, por AST) aparece en 15 módulos: `bootstrap` (ops, líneas 5), `dispatch` (runtime, líneas 16), `doctor_findings` (ops, líneas 154), `integrate` (runtime, líneas 18), `lifecycle_hooks` (core, líneas 14), `queue` (runtime, líneas 17), `runtime.herdr` (runtime, líneas 13), `runtime.initializer` (runtime, líneas 6), `services.atoms` (core, líneas 13), `services.closeout_gates` (core, líneas 14), `services.closure` (mixto, líneas 19), `services.review` (mixto, líneas 30), `services.targeted_tests` (ops, líneas 31), `testing.foreign_suites` (testing, líneas 15), `wake` (runtime, líneas 5). Ver R1.
- Vigencia comprobada en esta medición: ya no existen `deskops/workspace.py` (partido en `desk_inspection.py`, `desk_seed.py`, `project_identity.py`, `task_migrations.py`), `deskops/graph/atom_trace.py`, `ClosureService.close_auto` ni `split_atom`/`atoms split`. El split del prompt de `dispatch` ya está resuelto vía `prompt_view.py` (ver §dispatch). `services/closure.py` sigue siendo una sola clase `ClosureService` de 2 748 líneas; `services/review.py`, 1 135 líneas.
## Los cinco paquetes
Las tres capas del diagnóstico quedan en cinco paquetes. El uso se parte en tres: lo que toca el mundo (`runtime`), la lista única de operaciones (`operations`) y las superficies que exponen (`surfaces`). `deskops/testing/` queda fuera por ser público y de harness.
| Paquete | Capa | Qué contiene | Puede importar |
|---|---|---|---|
| `deskops/core` | Núcleo | Modelos, ciclo de vida, compuertas y evidencia, vistas del núcleo (prompt, Board, `next`), documentos del desk, tags/vocabulario puros. Sin git, sin subprocesos, sin scion, sin texto de ayuda. | `sldb`, `pydantic`, stdlib, `core` |
| `deskops/ops` | Operación y mantenimiento | Que el desk esté sano: doctor, bootstrap e init/scaffold, migraciones, registro de repos, grafo de chequeos, targeted tests (selección). | `core`, `runtime` (adaptadores), `sldb`, `ops` |
| `deskops/runtime` | Uso (efectos) | Lo que toca el mundo: git, scion, herdr, paseo, claude/pi (review launcher), cola, wake, dispatch. Adaptadores sin decisiones del workflow. | `core`, `sldb`, `runtime` |
| `deskops/operations` | Uso (contrato) | Una función por operación, la que publica MCP. Compone `core`, `ops` y `runtime`. | `core`, `ops`, `runtime`, `operations` |
| `deskops/surfaces` | Uso (superficies) | `cli` y sus comandos, `mcp`, `view`, render, cliente fino/resident. | solo `operations`, `surfaces` y tipos/datos de `core` (modelos, `errors`, config) |
Contratos de import-linter (los que valida la tarea de capas y después las guardas de E4):

1. `core` no importa `ops`, `runtime`, `operations` ni `surfaces`, ni `subprocess`.
2. `runtime` no importa `ops`, `operations` ni `surfaces`; `ops` no importa `operations` ni `surfaces` (sí puede usar los adaptadores de `runtime`).
3. `surfaces` importa solo `operations` y `surfaces`, más tipos/datos de `core` listados en el contrato (`models.*`, `errors`, `config`, `paths`); nada de lógica de `core`/`ops`/`runtime` directa.
4. `testing` (harness público) queda exento de la matriz, como hoy.
## Asignación por módulo
Una fila por archivo `.py` de `deskops/` en la medición (133). Columna **después**: lo que pasa en una etapa posterior. «Movido» marca destinos que cambian respecto del mapa del 2026-11-25, con su resolución en la sección siguiente. La tarea de capas solo mueve; no reescribe.
| Módulo hoy | Líneas | Paquete destino | Después / nota |
|---|---:|---|---|
| `deskops/__init__.py` | 1 | raíz: shim en `deskops/` (sin capa) |  |
| `deskops/__main__.py` | 6 | raíz: shim en `deskops/` (sin capa) |  |
| `deskops/about.py` | 101 | `core/about.py` (datos; ver R5) |  |
| `deskops/absolute_paths.py` | 350 | `ops/absolute_paths.py` |  |
| `deskops/atom_references.py` | 87 | `core/atom_references.py` |  |
| `deskops/atom_tags.py` | 322 | `core/atom_tags.py` (movido: ver R5) |  |
| `deskops/bootstrap.py` | 295 | `ops/bootstrap.py` | `subprocess` en ops: usar adaptador runtime (R1) |
| `deskops/cli/__init__.py` | 1 | `surfaces/cli/__init__.py` |  |
| `deskops/cli/commands/__init__.py` | 1 | `surfaces/cli/commands/__init__.py` |  |
| `deskops/cli/commands/atoms.py` | 285 | `surfaces/cli/commands/atoms.py` |  |
| `deskops/cli/commands/closeout.py` | 221 | `surfaces/cli/commands/closeout.py` |  |
| `deskops/cli/commands/config.py` | 25 | `surfaces/cli/commands/config.py` | nuevo desde bf4dd510; delega en `config` (core) |
| `deskops/cli/commands/core.py` | 82 | `surfaces/cli/commands/core.py` |  |
| `deskops/cli/commands/desk.py` | 551 | `surfaces/cli/commands/desk.py` |  |
| `deskops/cli/commands/doctor.py` | 277 | `surfaces/cli/commands/doctor.py` |  |
| `deskops/cli/commands/drawer.py` | 26 | `surfaces/cli/commands/drawer.py` |  |
| `deskops/cli/commands/drift.py` | 32 | `surfaces/cli/commands/drift.py` |  |
| `deskops/cli/commands/faq.py` | 111 | `surfaces/cli/commands/faq.py` |  |
| `deskops/cli/commands/graph.py` | 159 | `surfaces/cli/commands/graph.py` |  |
| `deskops/cli/commands/issue.py` | 38 | `surfaces/cli/commands/issue.py` |  |
| `deskops/cli/commands/materialize.py` | 34 | `surfaces/cli/commands/materialize.py` |  |
| `deskops/cli/commands/message.py` | 552 | `surfaces/cli/commands/message.py` |  |
| `deskops/cli/commands/operations.py` | 403 | `operations/` la lógica; el handler CLI queda en surfaces (ver R7) |  |
| `deskops/cli/commands/promote.py` | 130 | `surfaces/cli/commands/promote.py` |  |
| `deskops/cli/commands/repo.py` | 302 | `surfaces/cli/commands/repo.py` |  |
| `deskops/cli/commands/retire.py` | 27 | `surfaces/cli/commands/retire.py` |  |
| `deskops/cli/commands/review.py` | 140 | `surfaces/cli/commands/review.py` |  |
| `deskops/cli/commands/runs.py` | 54 | `surfaces/cli/commands/runs.py` | nuevo; delega en `services.runs` (core) |
| `deskops/cli/commands/runtime.py` | 229 | `surfaces/cli/commands/runtime.py` |  |
| `deskops/cli/commands/tags.py` | 51 | `surfaces/cli/commands/tags.py` |  |
| `deskops/cli/commands/testing.py` | 43 | `surfaces/cli/commands/testing.py` | nuevo; delega en `services.targeted_tests` (ops) |
| `deskops/cli/commands/view.py` | 837 | `surfaces/cli/commands/view.py` |  |
| `deskops/cli/main.py` | 249 | `surfaces/cli/main.py` |  |
| `deskops/cli/model_introspection.py` | 337 | `surfaces/cli/model_introspection.py` | 3 helpers de artefactos salen a core (R4) |
| `deskops/cli/parse_input.py` | 143 | `surfaces/cli/parse_input.py` |  |
| `deskops/cli/parser.py` | 81 | `surfaces/cli/parser.py` |  |
| `deskops/cli/registry.py` | 2471 | `surfaces/cli/registry.py` |  |
| `deskops/cli/render.py` | 124 | `surfaces/cli/render.py` |  |
| `deskops/cli/resident.py` | 29 | `surfaces/cli/resident.py` | hooks del resident de sldb; carga `cli.main`/`registry` |
| `deskops/cli/thin.py` | 45 | `surfaces/cli/thin.py` | cliente fino/resident; ENTRY a `cli.main` |
| `deskops/config.py` | 364 | `core/config.py` |  |
| `deskops/constants.py` | 4 | `core/constants.py` |  |
| `deskops/desk_inspection.py` | 388 | `ops/desk_inspection.py` | de `workspace.py` (710076c74): `bootstrap`, `desk_seed`, `project_identity` |
| `deskops/desk_paths.py` | 99 | `core/desk_paths.py` |  |
| `deskops/desk_seed.py` | 280 | `ops/desk_seed.py` | top-level sin imports de deskops; lazy a `lifecycle`, `graph.desk_graph`, `services.review.SYSTEM` (R2/R9) |
| `deskops/dispatch.py` | 1005 | `runtime/dispatch.py` (ver §dispatch y R6) |  |
| `deskops/doc_access.py` | 1246 | `core/doc_access.py` | cruza hoy: ver R2/R3/R4/R5 |
| `deskops/doc_readability.py` | 69 | `core/doc_readability.py` |  |
| `deskops/doctor_findings.py` | 352 | `ops/doctor_findings.py` | `subprocess` local (import en función) en ops (R1) |
| `deskops/domain_tree.py` | 375 | `core/domain_tree.py` | `bootstrap.MODEL_REFS` + `atom_tags` (R3/R5) |
| `deskops/errors.py` | 34 | `core/errors.py` |  |
| `deskops/foreign_files.py` | 129 | `ops/foreign_files.py` |  |
| `deskops/graph/__init__.py` | 1 | `ops/graph/__init__.py` |  |
| `deskops/graph/checks.py` | 238 | `ops/graph/checks.py` | ops; `desk_graph` pasa a core (R2): ops→core ok |
| `deskops/graph/desk_graph.py` | 75 | `core/project_graph.py` (movido; ver R2) |  |
| `deskops/graph/export.py` | 107 | `ops/graph/export.py` |  |
| `deskops/graph/paths.py` | 7 | `ops/graph/paths.py` |  |
| `deskops/graph/self_reflection.py` | 444 | `ops/graph/self_reflection.py` |  |
| `deskops/graph/view.py` | 202 | `ops/graph/view.py` |  |
| `deskops/identity.py` | 336 | `core/identity.py` (movido: ver R5) |  |
| `deskops/integrate.py` | 718 | `runtime/integrate.py` (ver D5/R6) | importa `graph.checks` ops (D5) |
| `deskops/lifecycle.py` | 729 | `core/lifecycle.py` | cruza: `desk_seed` (R2); importa `services.retire` (core, ok) |
| `deskops/lifecycle_hooks.py` | 95 | `core/lifecycle_hooks.py` (ejecución vía runtime; ver R1) | `subprocess` en core (R1) |
| `deskops/materializers/__init__.py` | 12 | `core/materializers/__init__.py` |  |
| `deskops/materializers/adr.py` | 55 | `core/materializers/adr.py` | nuevo; `doc_access` (core) + `models.adr` |
| `deskops/materializers/atoms.py` | 27 | `core/materializers/atoms.py` |  |
| `deskops/materializers/roles.py` | 113 | `core/materializers/roles.py` |  |
| `deskops/materializers/runtime_profiles.py` | 171 | `core/materializers/runtime_profiles.py` |  |
| `deskops/mcp_extension.py` | 27 | `surfaces/mcp_extension.py` | sonda FastMCP/sldb: solo `sldb.api`; no es la superficie real |
| `deskops/models/__init__.py` | 59 | `core/models/__init__.py` |  |
| `deskops/models/adr.py` | 139 | `core/models/adr.py` |  |
| `deskops/models/atom.py` | 183 | `core/models/atom.py` | `tag_vocabulary` (R5) y ciclo con `doc_access.slug_form` (R4) |
| `deskops/models/base.py` | 57 | `core/models/base.py` | `tag_vocabulary` (R5) |
| `deskops/models/board.py` | 126 | `core/models/board.py` |  |
| `deskops/models/crossroad.py` | 80 | `core/models/crossroad.py` |  |
| `deskops/models/faq.py` | 32 | `core/models/faq.py` |  |
| `deskops/models/inbox.py` | 93 | `core/models/inbox.py` |  |
| `deskops/models/materialization.py` | 61 | `core/models/materialization.py` |  |
| `deskops/models/pill.py` | 102 | `core/models/pill.py` |  |
| `deskops/models/pointers.py` | 53 | `core/models/pointers.py` |  |
| `deskops/models/protoatom.py` | 70 | `core/models/protoatom.py` |  |
| `deskops/models/repository.py` | 71 | `core/models/repository.py` |  |
| `deskops/models/review.py` | 197 | `core/models/review.py` | `tag_vocabulary` (R5) |
| `deskops/models/ritual.py` | 105 | `core/models/ritual.py` |  |
| `deskops/models/role.py` | 50 | `core/models/role.py` |  |
| `deskops/models/run.py` | 137 | `core/models/run.py` |  |
| `deskops/models/runtime_profile.py` | 123 | `core/models/runtime_profile.py` |  |
| `deskops/models/step.py` | 47 | `core/models/step.py` |  |
| `deskops/models/task.py` | 260 | `core/models/task.py` |  |
| `deskops/models/task_lifecycle.py` | 315 | `core/models/task_lifecycle.py` |  |
| `deskops/models/task_types.py` | 178 | `core/models/task_types.py` | `paths` (core) + relativos a `models.task`: intra-core ok |
| `deskops/models/validation.py` | 61 | `core/models/validation.py` |  |
| `deskops/operations.py` | 344 | `operations/` (pasa a operations) |  |
| `deskops/paths.py` | 24 | `core/paths.py` |  |
| `deskops/project_identity.py` | 79 | `core/project_identity.py` | de `workspace.py`; puro (constants/errors) |
| `deskops/prompt_view.py` | 236 | `core/prompt_view.py` (ya extraído; ver §dispatch) | de `workspace`/`dispatch`: ya es la vista de core; sin imports internos |
| `deskops/queue.py` | 379 | `runtime/queue.py` (ver R6) | importa surfaces `cli.render`/`cli.commands.message` (R6) |
| `deskops/runtime/__init__.py` | 26 | `runtime/__init__.py` |  |
| `deskops/runtime/desk_agents.py` | 117 | `surfaces/view/desk_agents.py` (ver R6) |  |
| `deskops/runtime/grouping.py` | 70 | `runtime/grouping.py` |  |
| `deskops/runtime/herdr.py` | 304 | `runtime/herdr.py` |  |
| `deskops/runtime/initializer.py` | 116 | `runtime/initializer.py` | importa `operations` (R6) |
| `deskops/runtime/paseo.py` | 79 | `runtime/paseo.py` | de `dispatch`: argv/JSON puros, sin subprocess propio |
| `deskops/runtime/scion.py` | 1143 | `runtime/scion.py` |  |
| `deskops/runtime/supervise.py` | 113 | `runtime/supervise.py` |  |
| `deskops/runtime/task.py` | 71 | `core/task_view.py` (movido: Task/host_*; ver R4) |  |
| `deskops/services/__init__.py` | 6 | `core/__init__.py` |  |
| `deskops/services/adr.py` | 99 | `core/adr.py` | nuevo; `doc_access`+`models.adr` (core) |
| `deskops/services/atoms.py` | 914 | `core/atoms.py` | `subprocess` git ls-files + `operations` + `graph.checks` (R1/R10/R6) |
| `deskops/services/closeout_gates.py` | 537 | `core/closeout_gates.py` | `subprocess` git + `identity` (R1/R5) |
| `deskops/services/closure.py` | 2748 | partir: `core/closure.py` + `runtime/git_closeout.py` (+ glue: ver §ClosureService) |  |
| `deskops/services/drawer.py` | 436 | `core/drawer.py` |  |
| `deskops/services/issues.py` | 363 | `core/issues.py` |  |
| `deskops/services/references.py` | 151 | `core/references.py` | `graph.desk_graph` pasa a core (R2): core→core ok |
| `deskops/services/replace.py` | 140 | `core/replace.py` |  |
| `deskops/services/retire.py` | 196 | `core/retire.py` |  |
| `deskops/services/review.py` | 1135 | partir: `core/review.py` + `runtime/review_launcher.py` (ver §review) |  |
| `deskops/services/runs.py` | 144 | `core/runs.py` | nuevo; índice JSONL de runs externos |
| `deskops/services/targeted_tests.py` | 400 | `ops/targeted_tests.py` (ejecución vía runtime; ver R1) | nuevo; `subprocess` git+pytest (R1) |
| `deskops/services/tasks.py` | 480 | `core/tasks.py` | `operations` + `bootstrap` + `runtime.Task` (R2/R3/R4) |
| `deskops/sldb_layout.py` | 32 | `ops/migrations/sldb_layout.py` |  |
| `deskops/slugs.py` | 15 | `core/slugs.py` |  |
| `deskops/specs/__init__.py` | 10 | `core/specs/__init__.py` |  |
| `deskops/specs/compiler.py` | 162 | `core/specs/compiler.py` | `cli.model_introspection` (R4) |
| `deskops/tag_migration.py` | 137 | `ops/tag_migration.py` | `tag_vocabulary` pasa a core (R5): ops→core ok |
| `deskops/tag_vocabulary.py` | 63 | `core/tag_vocabulary.py` (movido: ver R5) |  |
| `deskops/task_migrations.py` | 410 | `ops/migrations/task_migrations.py` | llega de `workspace.py`; `bootstrap`+modelos |
| `deskops/task_policy.py` | 118 | `core/task_policy.py` |  |
| `deskops/testing/__init__.py` | 1 | se queda: `deskops/testing/` (exento, público) |  |
| `deskops/testing/foreign_suites.py` | 86 | se queda: `deskops/testing/` (exento, público) | `subprocess` propio de harness: exento por ser testing público |
| `deskops/wake.py` | 43 | `runtime/wake.py` |  |
| `deskops/workflow/__init__.py` | 1 | `core/workflow/__init__.py` |  |
| `deskops/workflow/next_actions.py` | 30 | `core/workflow/next_actions.py` |  |

## Resolución de imports que cruzan capas
Cada arista del apéndice lleva un código R. Salidas posibles: **mover** el módulo a otra capa, **invertir** la dependencia (inyección o protocolo en `core`), o **reexport**. Lo que exige decisión de diseño queda marcado «decisión pendiente» (D) con opciones; no se inventa.
### R1 — `subprocess` en módulos destinados a `core` (invertir)
- `lifecycle_hooks.py:14,77-82` (`run_hooks`, core): partir datos/ejecución. `HookFailure`/`log_path` quedan en `core/lifecycle_hooks.py`; la ejecución pasa a un protocolo `HookRunner` en `core` implementado en `runtime/hooks.py` (o función inyectada). `services.tasks` llama vía el runner inyectado por `operations`.
- `services/atoms.py:13,135-138` (`scan_citations`, `git ls-files`, core): extraer el listado versionado a un adaptador `runtime` (p. ej. `runtime/git_files.list_tracked_files`); `scan_citations` recibe la lista o un callable. Alternativa menor: mover solo `scan_citations` a `ops` — **decisión pendiente D6a**.
- `services/closeout_gates.py:14,288,308,320` (`reference_points_to_commit`/`full_commit_sha`, git rev-parse/ancestor, core): mover esas dos funciones a `runtime/git_refs.py`; `CloseoutGatesService` las recibe por protocolo `GitRefChecker` en `core` (inyectado por `operations`).
- Partes de `services/closure.py` (2 748 L., `import subprocess` en :19; usos en :510,540,1356,1425,2568-2743) y `services/review.py` (:30,616-620): van con su parte `runtime` (§ClosureService, §review), no quedan en `core`.
- `subprocess` en destino `ops` no cambia de capa pero sí de mecanismo: `bootstrap.py:5,105` (git rev-parse para el merge driver) y `doctor_findings.py:154,161` (`git log` de `closed_task_ids`, import local) deben usar el adaptador git de `runtime` en vez de `subprocess` directo; `services/targeted_tests.py:31,64,371` (ops) delega la ejecución de git/pytest en un runner de `runtime`.
- Correctos tal cual: `dispatch`, `integrate`, `queue`, `wake`, `runtime/herdr`, `runtime/initializer` (runtime) y `testing/foreign_suites` (testing).
### R2 — `core` → `ops` por scaffold y grafo (mover constantes + invertir el seeder)
- `graph/desk_graph.py:31` → `desk_seed.DESK_DECLARATION_PATH` y `atom_tags.py:27` (misma constante): **mover** `DESK_DECLARATION_PATH`/`DESK_DATA_PATH` de `desk_seed.py:34` a `core/paths.py` (ya usa `data_path`); `desk_seed` las reexporta. Con eso `desk_graph.py` puede moverse a `core/project_graph.py` sin tocar `ops`, y sus consumidores en `core` (`services/references.py:25`, `services/closeout_gates.py:338`) y en `ops` (`graph/checks.py:19`, `view.py:17`, `export.py:14`) quedan en regla.
- `doc_access.py:59` → `desk_seed.seed_desk` (usado en `ensure_workspace`, :204-207, y desde :1071) y `lifecycle.py:717,720` → `seed_desk`/`apply_desk_includes`: **decisión pendiente D2**. Opciones: (a) protocolo `DeskSeeder` en `core` inyectado por `operations` (`ensure_workspace(root, seeder)`) — conserva los callers de `core`; (b) `ensure_workspace`/siembra suben a `ops` y `core` deja de sembrar (los callers pasan por `operations`) — más limpia de capas, más cambios de callers. Recomendada (a) para E1.
- `desk_seed.py:183` → `graph.desk_graph.declared_desk_graph` y `:203` → `lifecycle` quedan en regla si `desk_graph` es `core` y `lifecycle` es `core` (`ops`→`core` permitido). El único cruce de `desk_seed` es `services.review.SYSTEM` (:105): ver R9.
### R3 — `core` → `ops` por `bootstrap` (mover tablas/helper)
- `domain_tree.py:28` → `bootstrap.MODEL_REFS` (usos :299-300; tabla en `bootstrap.py:22`): **mover** la tabla `MODEL_REFS` a `core/models/registry.py`; `bootstrap` la reexporta mientras sus usos internos (:141,153,192) se adaptan.
- `services/tasks.py:59-61` → `bootstrap.SLDBBootstrap()._registered_model_entries(...)` (helper privado, `bootstrap.py:270`): **mover** la lectura de entradas registradas de `store.yaml` a una función de `core` (p. ej. `core/store_models.registered_model_entries(store_path)`); la usan `bootstrap` y `tasks` sin subproceso. Alternativa si no se quiere tocar `bootstrap` en E1: invertir con un provider inyectado desde `operations` — queda como fallback, no como plan.
### R4 — `core` → `runtime`/`surfaces`, y ciclo con `doc_access` (mover)
- `doc_access.py:80` → `runtime.Task` (instanciado en :1005) y `services/tasks.py:22-23` → `runtime.Task`/`host_of`/`host_values`: **mover** `runtime/task.py` (71 L., dataclass puro + `host_*`) a `core/task_view.py`; `deskops.runtime` reexporta `Task`/`TransitionResult` como shim. Desaparecen los dos cruces `core`→`runtime` y el de `operations`→`runtime.Task` pasa a `operations`→`core`.
- `specs/compiler.py:11` → `cli.model_introspection` (usos :98,133,145,147): **mover** `artifact_id_pattern`/`artifact_status_default`/`artifact_tags_default` y su `_artifact_defaults` (`cli/model_introspection.py`, bloque final, ~:317-337) a `core` (junto a `specs` o en `core/models/introspection.py`, leyendo `__artifact__`/`ARTIFACT_MODELS`); `cli.model_introspection` las reexporta para `cli.registry`. Nota: `_artifact_defaults` importa `doc_access.ARTIFACT_MODELS` (lazy) — dentro de `core` es un ciclo intra-capa que E1 debe romper moviendo `ARTIFACT_MODELS` o pasando el mapa por parámetro (**decisión pendiente D6b**, menor).
- `models/atom.py:48-49` → `doc_access.slug_form` (lazy, ciclo `models`↔`doc_access`): **mover** `slug_form` (`doc_access.py:171`) a `core/slugs.py` junto a `ascii_slug`; `doc_access` la reexporta. Intra-`core`, pero rompe el ciclo.
### R5 — Mover vocabulario, identidad y tags a `core` (cambia el mapa viejo)
El mapa del 2026-11-25 asignaba estos tres a `ops/tags`/`ops/identity`. Hoy los consumen validadores y servicios de `core`, y los tres son puros (sin subprocess ni sistemas): se propone moverlos a `core` con shim de reexport en la ruta vieja. Si se prefiere no mover `identity`, la alternativa es un protocolo `RepositoryResolver` en `core` implementado en `ops` (**decisión pendiente D3**); para `tag_vocabulary` y `atom_tags` no hay alternativa sin esa misma inversión.
- `tag_vocabulary.py` (63 L., solo `sldb.store.semantic_tags`) → `core/tag_vocabulary.py`. Elimina `models/atom.py:181`, `models/base.py:44`, `models/review.py:170` → ops. `tag_migration.py` (`ops`) pasa a importar de `core`.
- `identity.py` (336 L., solo `config`+`models`+`sldb`) → `core/identity.py`. Elimina `doc_access.py:1168` (`resolve_registered_root`) y `services/closeout_gates.py:20` (`RegisteredRepository`, TYPE_CHECKING) → ops; `foreign_files.py:23` ya es `ops`→`core`.
- `atom_tags.py` (322 L., `models.atom` + lazy a la declaración, que R2 mueve a `core/paths`) → `core/atom_tags.py`. Elimina `doc_access.py:54`, `domain_tree.py:27`, `services/atoms.py:20` → ops.
- `about.py` (101 L., datos puros) → `core/about.py` (datos del desk: `DESK_FOLDERS`, criterio `hitl/`). El texto `ABOUT_TEXT` para la CLI puede reexportarlo `surfaces`. Elimina el `ops`→`surfaces` latente de `doctor` leyendo `about`.
### R6 — `runtime` → `operations`/`surfaces`/`ops` (invertir o subir la orquestación)
- `dispatch.py:483-495,621-624` → `operations.DeskopsOperations(...).task_prompt(...)`: **decisión pendiente D4**. Opciones: (a) `operations` inyecta un `prompt_factory(task_id, role, ...)` en `dispatch.start` (recomendada: mínima, `runtime` no conoce `operations`); (b) la orquestación de `start` sube a `operations` y `runtime` queda solo con lanzadores (`_scion`/`_paseo`/`_git`). Con (a), `dispatch` usa `core/prompt_view.build_task_prompt` a través del callback.
- `runtime/initializer.py:14,40` → `operations.DeskopsOperations.list_tasks()`: **invertir** — `initialize_desk(root, task_count=...)` recibe un callable/contador desde el caller (`operations`/surface); el conteo sale de `runtime`.
- `runtime/desk_agents.py` (destino `surfaces/view`) → `cli.commands.runtime.RuntimeCLI._project_agent` (lazy) y `runtime.herdr`: **mover** `_project_agent` a la proyección de `runtime/herdr` o a `operations.view`; la vista compone vía `operations.agents_view(...)` y no importa la CLI ni `herdr` directo.
- `queue.py:25,366` → `cli.render.render` y `:130` → `cli.commands.message.MessageCLI`: **mover/invertir**. `queue` deja de renderizar (devuelve datos; la surface renderiza) y el envío de mensajes sale de la clase CLI a una función de dominio en `core`/`operations` que `queue` pueda llamar sin importar surfaces. No es mover `queue` a surfaces: es sacarle las dos dependencias de presentación/CLI.
- `services/atoms.py:587` → `graph.checks.find_missing_graph_references` (`core`→`ops`, lazy) y `integrate.py:243` → `graph.checks.find_missing_graph_references` (`runtime`→`ops`): **decisión pendiente D5**. Opciones: (a) el chequeo de grafo se inyecta como callback desde `operations`; (b) la orquestación de `integrate` (gates de fase, pushes, cierre) sube a `operations/integrate.py` y `runtime` conserva worktree/push/commit. Recomendada (b) si D5 se acepta, porque `integrate` ya compone gates+push+commit; (a) es el paso mínimo.
### R7 — `operations` → `surfaces` (no fundir el handler CLI)
- `cli/commands/operations.py` (403 L.) → `cli.parse_input` y `cli.render`: el plan viejo decía «se funde con `operations.py`». Corrección: se funde la **lógica** en `operations`; el handler CLI (parseo+render) **queda en `surfaces`** como adaptador fino que llama a `DeskopsOperations`. Fundir el archivo entero reintroduciría `operations`→`surfaces`. Ver §ClosureService para el mismo patrón con `services.closure`.
### R8 — `surfaces` → todo lo demás (bajar la lógica a `operations`)
Es el grueso de cruces (ver apéndice). Resolución única con dos subcasos:
- **R8-tipos** (`surfaces`→`models.*`, `errors`, `config`, `paths`, `about`, `project_identity`, `doc_readability`): se mantienen; el contrato 3 los allowlista explícitamente en import-linter por módulo destino, no por capa entera.
- **R8** (resto: `surfaces`→`core` lógica como `doc_access`, `lifecycle`, `services.drawer/issues/retire/replace/runs/review`, `domain_tree`, `materializers.*`, y todo `surfaces`→`ops`/`runtime`/`mixto`): cada comando baja su lógica a un método de `operations` (`DeskopsOperations`) y la surface queda en parseo/render. Esto **no es solo mover archivos**: `cli/commands/{doctor,desk,core,message,tags,runtime,view}.py`, `cli/main.py` y `cli/registry.py` importan hoy `bootstrap`, `identity`, `herdr/scion`, `queue/wake`, `graph.*`, etc. directamente. E1 debe hacerlo comando por comando (empezando por los que ya delegan en un solo servicio: `drawer`→`services.drawer`, `issue`→`services.issues`, `retire`→`services.retire`, `runs`→`services.runs`, `testing`→`services.targeted_tests`, `config`→`config`); el resto necesita primero el método nuevo en `operations` (**decisión pendiente D1** en la forma: ¿método por operación en la fachada existente, o submódulos por dominio dentro de `operations`?).
### R9 — `desk_seed` (ops) → constantes de `review` (mixto)
- `desk_seed.py:105` → `services.review.SYSTEM` (constante del prompt del revisor, `services/review.py:44`): **mover** las constantes del prompt (`SYSTEM`, `SELECTION`, `MODEL`, flags de aislamiento) a la parte `core` de review (`core/review.py` o `core/review_prompts.py`); `desk_seed` (ops→core) y el launcher (runtime→core) leen de ahí. No hace falta inyección.
### R10 — `core` → `operations`: servicios que guardan la fachada (invertir)
Aunque `operations`→`core` está permitido, el sentido inverso no: `services/tasks.py:28,85-89`, `services/atoms.py:27,201-205` y `services/closure.py:52,271-277` reciben `DeskopsOperations` en el constructor: `tasks` y `closure` usan `self._ops` (`read_snapshot`, `task_record`, `task_document`, `snapshot`; `closure` además `closeout_gates`/`registered_task_types`), mientras que `atoms` solo guarda `_ops` y de él extrae `root`/`desk_root`/`logger` (`services/atoms.py:201-205`, sin otro uso de `_ops`). **Decisión pendiente D1** (la misma de R8, vista desde el otro lado): (a) protocolo estrecho en `core` (`TaskReader`/`OperationsContext` con raíz, snapshot y lecturas de tareas) implementado por `operations` — recomendada, conserva los servicios en `core`; (b) mover los servicios a `operations` — rompe el mapa viejo y mezcla dominio con contrato. Con (a), `closeout_gates` deja de llegar vía `_ops` y se inyecta como servicio de `core` entre servicios.
## Los módulos que se parten
### `services/closure.py` (2 748 líneas, una sola clase `ClosureService` en :237) — decisión pendiente D-CLOSURE
El mapa viejo la partía «por funciones». Hoy `_close` (:1195-1487) entrelaza en el mismo método/try: snapshot de `.sldb` (:2562), chequeo de compuertas `run_gates`→`_gate_outcome` (:1223-1228), baja de la tarea del Board dentro de `desk_transaction`, staging `git add`, commit con `subprocess.run` (:1425), amend del índice de runs y rollback (`_restore_index`, reescritura de bytes) en el `except`. No hay una «parte de compuertas» separable sin rediseño previo. Partición propuesta por rangos (verificados por lectura del archivo):
- **A `runtime/git_closeout.py`** (efectos git): `_git` (:2742-2747), `_sldb_snapshot` (:2562-2591), `_restore_index` (:2592-2595), `_in_head` (:2610-2620), `_record_uncommitted_task` (:2621-2641), `_git_ignores` (:2642-2648), `_git_ignored` (:2681-2693), `_git_knows` (:2694-2703), `_remove_reviews` (:2731-2741), `_untrack_closed_reviews` (:2723-2730) y el `subprocess.run` de commit/amend dentro de `_close`.
- **A `core/closure.py`** (compuertas, evidencia y decisión): helpers puros :74-206 (`_transition_path`, `target_covers`, …), `ClosureOutcome`/`CloseoutGateReport` (:215-236), `_gate_outcome` (:1488-1521), `closeout_rule_findings` (:1522-1557), `_closing_edge_check` (:1558-1625), `_completes_edge_finding` (:1626-1652), `verify_task_closeout` (:1653-1839), `_write_evidence_receipts`/`_evidence_facts`/ligado (:1840-2140), `build_closeout_graph_context` (:2089-2098) y el gate de enlaces (:2140-2210). Ojo: `verify_task_closeout` e `_write_evidence_receipts` **escriben** recibos — quedan en `core` solo si escribir documentos del desk se considera núcleo (hoy `doc_access.write_doc` ya vive en `core`); si no, **decisión pendiente** menor dentro de D-CLOSURE.
- **Glue (rutas públicas)**: `close_manual` (:279), `close_superseded` (:312), `close_superseded_many` (:392), `defer_task` (:599), `close_resolved_by` (:731), `close_retired` (:954), `close_with_run` (:1065) y el cuerpo de `_close`. **Decisión pendiente D-CLOSURE**: (A) el glue queda en `core/closure.py` llamando a dos protocolos inyectados (`GitCloseout` de `runtime`, `GateEvaluator` de `core`) — `operations` instancia con los adaptadores; (B) el glue sube a `operations/closure.py` y compone `core`+`runtime` directamente — más alineado con las capas (es exactamente el trabajo de `operations`) y con R10, pero cambia quién posee `ClosureService` y obliga a rehacer los callers en `cli/commands/closeout.py`. Recomendada (B) a mediano plazo; para E1, paso seguro en ambos casos: 1) extraer `runtime/git_closeout` tras un protocolo sin mover `_close`, 2) mover compuertas/evidencia a `core`, 3) decidir la sede de `_close`.
### `dispatch.py` (1 005 líneas) — split ya resuelto, no partir
El mapa viejo partía `dispatch.py` entre prompt (`core`) y efectos (`runtime`). **Ese split ya ocurrió**: `prompt_view.py` (236 L., sin imports de deskops) es la vista de `core`, y `dispatch` solo la consume vía `operations.task_prompt` (:495,:624 — cruce R6/D4). `dispatch.py` entero va a `runtime/dispatch.py`; los lanzadores `_scion`/`_paseo`/`_git` (:39-181) ya son efectos. No queda «parte del prompt» que extraer.
### `services/review.py` (1 135 líneas) — partir recibos/launcher
- **A `core/review.py`** (recibos y disposición): `Bundle` (:128-150), `_write_review` (:707-767), `record_receipt` (:768-852), `dispose` (:853-874), `_review_records`/`_contract_sha`/`_state_for_key`/`_record_key` (:893-973), `status` y `_status_*` (:974-1052), más las constantes del prompt (R9) y el armado de entrada (`_bundle_input` :366-440, `_node_input` :504-546, preflight :325-336).
- **A `runtime/review_launcher.py`** (efectos): `_load_engine`/`_argv`/`_claude_argv`/`_command` (:203-275) y `_run_one` (:584-699, `subprocess.run` en :616-620), incluido el import lazy a `runtime.scion.task_contract_sha256` (:112) que en `runtime` es intra-capa.
- **Glue**: `ReviewService.__init__` (:179), `run_task` (:1053-1089) y `run_nodes` (:1090+) coordinan ambos; misma decisión D-CLOSURE (protocolo `ReviewLauncher` en `core` o glue en `operations`).
## Lo que se borra antes de mover (verificado en la medición)
Siguen borrados y no se mueven: `deskops/graph/atom_trace.py`, `ClosureService.close_auto`, `split_atom` y el comando `atoms split` (0 apariciones en el grafo). `deskops/workspace.py` ya no existe: sus sucesores están asignados arriba (`desk_inspection`, `desk_seed`, `project_identity`, `task_migrations`, `sldb_layout`).
## Reexports (shims) durante la mudanza
Todo módulo movido deja en su ruta vieja un módulo que solo reexporta desde su lugar nuevo, con un comentario que nombra a su consumidor, hasta que la tarea de migración de consumidores borre el shim:

| Ruta vieja | Destino | Consumidores que la justifican hoy |
|---|---|---|
| `deskops.tag_vocabulary` | `core/tag_vocabulary` | `models.{atom,base,review}`, `tag_migration` |
| `deskops.identity` | `core/identity` | `doc_access`, `services.closeout_gates`, `foreign_files`, `cli.*` |
| `deskops.atom_tags` | `core/atom_tags` | `doc_access`, `domain_tree`, `services.atoms`, `cli.commands.{atoms,core,desk}` |
| `deskops.runtime.task` (`Task`) | `core/task_view` | `doc_access`, `services.tasks`, `operations`, externo vía `deskops.runtime` |
| `deskops.graph.desk_graph` | `core/project_graph` | `services.{references,closeout_gates}`, `graph.*`, `desk_seed` |
| `deskops.desk_seed` (constantes) | `core/paths` | `atom_tags`, `graph.desk_graph` |
| `deskops.doc_access.slug_form` | `core/slugs` | `models.atom` |
| `deskops.bootstrap.MODEL_REFS` | `core/models/registry` | `domain_tree`, `bootstrap` |
| `deskops.cli.model_introspection` (3 helpers) | `core` (specs/introspection) | `specs.compiler`, `cli.registry` |
| `deskops.about` (texto) | `surfaces` reexporta | `cli.main`, `cli.commands.{doctor,faq}` |
| `deskops.services`, `deskops.graph` (`__init__`s) | — | se borran/refunden al partir; sin shim de paquete |
Las rutas públicas que otros repos importan (`deskops.doc_access`, `deskops.lifecycle`, `deskops.operations`, `deskops.models`, `deskops.testing.foreign_suites`, `deskops.cli.main`) no se midieron en esta corrida fuera de deskops; E1 debe revalidarlas con grep externo antes de crear shims (la tabla vieja del 2026-11-25 queda como antecedente, no como medición de hoy).
## Decisiones pendientes (resumen)
- **D1** — Forma de bajar lógica a `operations` y de romper `services`→`operations`: (a) protocolo(s) en `core` implementados por `operations` [recomendada], o (b) mover servicios a `operations`. Afecta a R10 y R8.
- **D2** — Siembra del desk (`ensure_workspace`/`seed_desk`): (a) protocolo `DeskSeeder` en `core` inyectado [recomendada para E1], o (b) siembra solo desde `ops`/`operations`. Afecta a `doc_access` y `lifecycle`.
- **D3** — `identity`: mover a `core` [propuesta R5] o mantenerla en `ops` tras un protocolo `RepositoryResolver`.
- **D4** — `dispatch`→`operations.task_prompt`: (a) `prompt_factory` inyectado [recomendada], o (b) orquestación de `start` en `operations`.
- **D5** — `integrate`: (a) chequeo de grafo inyectado, o (b) orquestación en `operations` y efectos en `runtime` [recomendada si se acepta el alcance].
- **D6** — Menores: (a) sede de `scan_citations` (git ls-files) si no se acepta el adaptador de R1; (b) sede de `ARTIFACT_MODELS` para romper el ciclo de R4. Y dentro de D-CLOSURE, si `verify`/recibos que escriben son `core` u `ops`.
- **D-CLOSURE** — Sede del glue de cierre y de review: (A) `core` con protocolos inyectados, o (B) `operations` componiendo `core`+`runtime` [recomendada a mediano plazo].
## Decisiones adoptadas para ejecutar E1 (2026-12-13)

JP autorizó E1. Para no frenarlo, el coordinador adopta la opción recomendada de cada decisión pendiente; JP puede revertir cualquiera y E1 se ajusta en el paquete que toque.

- **D1:** (a) protocolos en `core` que implementa `operations`.
- **D2:** (a) protocolo `DeskSeeder` en `core`, inyectado.
- **D3:** `identity` se mueve a `core` (R5).
- **D4:** (a) `prompt_factory` inyectado en `dispatch`.
- **D5:** (b) la orquestación de `integrate` va en `operations` y sus efectos en `runtime`.
- **D6:** (a) `scan_citations` detrás del adaptador de R1; (b) `ARTIFACT_MODELS` en `core` para romper el ciclo de R4.
- **D-CLOSURE:** (B) el glue de cierre y de review va en `operations`, componiendo `core` y `runtime`; primero el paso seguro que no toca `_close`.

## Qué no decide este mapa
- Si `cli/commands/*` sobrevive como surface: eso lo decide E2 (CLI generado). Este mapa solo dice qué debe dejar de importar.
- Qué se borra porque sldb ya lo hace: eso es E3. Este mapa solo pone cada cosa en su capa para que E3 la encuentre.
- Mover código: fuera de alcance de esta tarea; E1 ejecuta lo decidido aquí (con D1-D6 y D-CLOSURE resueltas).
## Apéndice A — Aristas que cruzan capas (medición grimp)
124 aristas directas con destino fuera de la matriz permitida (matriz estricta: `core`⊄ tipos para `surfaces`, ver R8-tipos). Una fila por arista; la columna R enlaza con su resolución.
| Desde | Hacia | R |
|---|---|---|
| `deskops.atom_tags` | `deskops.desk_seed` | R2 |
| `deskops.cli.commands.atoms` | `deskops.atom_tags` | R8 |
| `deskops.cli.commands.atoms` | `deskops.domain_tree` | R8 |
| `deskops.cli.commands.closeout` | `deskops.dispatch` | R8 |
| `deskops.cli.commands.closeout` | `deskops.doc_access` | R8 |
| `deskops.cli.commands.closeout` | `deskops.services.closure` | R8/§partir |
| `deskops.cli.commands.config` | `deskops.config` | R8-tipos |
| `deskops.cli.commands.config` | `deskops.errors` | R8-tipos |
| `deskops.cli.commands.core` | `deskops.atom_tags` | R8 |
| `deskops.cli.commands.core` | `deskops.bootstrap` | R8 |
| `deskops.cli.commands.core` | `deskops.desk_inspection` | R8 |
| `deskops.cli.commands.core` | `deskops.desk_seed` | R8 |
| `deskops.cli.commands.core` | `deskops.lifecycle` | R8 |
| `deskops.cli.commands.core` | `deskops.project_identity` | R8-tipos |
| `deskops.cli.commands.desk` | `deskops.atom_tags` | R8 |
| `deskops.cli.commands.desk` | `deskops.bootstrap` | R8 |
| `deskops.cli.commands.desk` | `deskops.desk_inspection` | R8 |
| `deskops.cli.commands.desk` | `deskops.desk_seed` | R8 |
| `deskops.cli.commands.desk` | `deskops.doctor_findings` | R8 |
| `deskops.cli.commands.desk` | `deskops.errors` | R8-tipos |
| `deskops.cli.commands.desk` | `deskops.lifecycle` | R8 |
| `deskops.cli.commands.desk` | `deskops.models` | R8-tipos |
| `deskops.cli.commands.desk` | `deskops.paths` | R8-tipos |
| `deskops.cli.commands.desk` | `deskops.services.replace` | R8 |
| `deskops.cli.commands.desk` | `deskops.task_migrations` | R8 |
| `deskops.cli.commands.doctor` | `deskops.about` | R8-tipos |
| `deskops.cli.commands.doctor` | `deskops.absolute_paths` | R8 |
| `deskops.cli.commands.doctor` | `deskops.bootstrap` | R8 |
| `deskops.cli.commands.doctor` | `deskops.config` | R8-tipos |
| `deskops.cli.commands.doctor` | `deskops.desk_inspection` | R8 |
| `deskops.cli.commands.doctor` | `deskops.desk_seed` | R8 |
| `deskops.cli.commands.doctor` | `deskops.doc_access` | R8 |
| `deskops.cli.commands.doctor` | `deskops.doc_readability` | R8-tipos |
| `deskops.cli.commands.doctor` | `deskops.doctor_findings` | R8 |
| `deskops.cli.commands.doctor` | `deskops.foreign_files` | R8 |
| `deskops.cli.commands.doctor` | `deskops.identity` | R8 |
| `deskops.cli.commands.doctor` | `deskops.lifecycle` | R8 |
| `deskops.cli.commands.doctor` | `deskops.models` | R8-tipos |
| `deskops.cli.commands.doctor` | `deskops.paths` | R8-tipos |
| `deskops.cli.commands.doctor` | `deskops.sldb_layout` | R8 |
| `deskops.cli.commands.drawer` | `deskops.services.drawer` | R8 |
| `deskops.cli.commands.drift` | `deskops.errors` | R8-tipos |
| `deskops.cli.commands.drift` | `deskops.graph.self_reflection` | R8 |
| `deskops.cli.commands.drift` | `deskops.materializers.roles` | R8 |
| `deskops.cli.commands.drift` | `deskops.materializers.runtime_profiles` | R8 |
| `deskops.cli.commands.faq` | `deskops.paths` | R8-tipos |
| `deskops.cli.commands.graph` | `deskops.errors` | R8-tipos |
| `deskops.cli.commands.graph` | `deskops.graph.checks` | R8 |
| `deskops.cli.commands.graph` | `deskops.graph.export` | R8 |
| `deskops.cli.commands.graph` | `deskops.graph.self_reflection` | R8 |
| `deskops.cli.commands.graph` | `deskops.graph.view` | R8 |
| `deskops.cli.commands.issue` | `deskops.services.issues` | R8 |
| `deskops.cli.commands.materialize` | `deskops.materializers.adr` | R8 |
| `deskops.cli.commands.materialize` | `deskops.materializers.roles` | R8 |
| `deskops.cli.commands.message` | `deskops.config` | R8-tipos |
| `deskops.cli.commands.message` | `deskops.doc_access` | R8 |
| `deskops.cli.commands.message` | `deskops.errors` | R8-tipos |
| `deskops.cli.commands.message` | `deskops.identity` | R8 |
| `deskops.cli.commands.message` | `deskops.models` | R8-tipos |
| `deskops.cli.commands.message` | `deskops.queue` | R8 |
| `deskops.cli.commands.message` | `deskops.wake` | R8 |
| `deskops.cli.commands.operations` | `deskops.cli.parse_input` | R7 |
| `deskops.cli.commands.operations` | `deskops.cli.render` | R7 |
| `deskops.cli.commands.promote` | `deskops.doc_access` | R8 |
| `deskops.cli.commands.promote` | `deskops.models` | R8-tipos |
| `deskops.cli.commands.promote` | `deskops.services.drawer` | R8 |
| `deskops.cli.commands.repo` | `deskops.doc_access` | R8 |
| `deskops.cli.commands.repo` | `deskops.errors` | R8-tipos |
| `deskops.cli.commands.repo` | `deskops.identity` | R8 |
| `deskops.cli.commands.repo` | `deskops.models` | R8-tipos |
| `deskops.cli.commands.repo` | `deskops.project_identity` | R8-tipos |
| `deskops.cli.commands.retire` | `deskops.services.retire` | R8 |
| `deskops.cli.commands.review` | `deskops.errors` | R8-tipos |
| `deskops.cli.commands.review` | `deskops.services.review` | R8/§partir |
| `deskops.cli.commands.runs` | `deskops.services.runs` | R8 |
| `deskops.cli.commands.runtime` | `deskops.config` | R8-tipos |
| `deskops.cli.commands.runtime` | `deskops.runtime.grouping` | R8 |
| `deskops.cli.commands.runtime` | `deskops.runtime.herdr` | R8 |
| `deskops.cli.commands.runtime` | `deskops.runtime.initializer` | R8 |
| `deskops.cli.commands.runtime` | `deskops.runtime.scion` | R8 |
| `deskops.cli.commands.runtime` | `deskops.runtime.supervise` | R8 |
| `deskops.cli.commands.tags` | `deskops.errors` | R8-tipos |
| `deskops.cli.commands.tags` | `deskops.tag_migration` | R8 |
| `deskops.cli.commands.testing` | `deskops.services.targeted_tests` | R8 |
| `deskops.cli.commands.view` | `deskops.doc_access` | R8 |
| `deskops.cli.commands.view` | `deskops.lifecycle` | R8 |
| `deskops.cli.commands.view` | `deskops.models` | R8-tipos |
| `deskops.cli.commands.view` | `deskops.services.closeout_gates` | R8 |
| `deskops.cli.main` | `deskops.about` | R8-tipos |
| `deskops.cli.main` | `deskops.bootstrap` | R8 |
| `deskops.cli.main` | `deskops.config` | R8-tipos |
| `deskops.cli.main` | `deskops.doc_access` | R8 |
| `deskops.cli.main` | `deskops.errors` | R8-tipos |
| `deskops.cli.main` | `deskops.identity` | R8 |
| `deskops.cli.main` | `deskops.paths` | R8-tipos |
| `deskops.cli.model_introspection` | `deskops.doc_access` | R8 |
| `deskops.cli.model_introspection` | `deskops.models` | R8-tipos |
| `deskops.cli.model_introspection` | `deskops.models.base` | R8-tipos |
| `deskops.cli.parse_input` | `deskops.models` | R8-tipos |
| `deskops.cli.registry` | `deskops.errors` | R8-tipos |
| `deskops.cli.registry` | `deskops.identity` | R8 |
| `deskops.cli.registry` | `deskops.models` | R8-tipos |
| `deskops.cli.resident` | `deskops.doc_access` | R8 |
| `deskops.desk_seed` | `deskops.services.review` | R9 |
| `deskops.dispatch` | `deskops.operations` | R6 |
| `deskops.doc_access` | `deskops.desk_seed` | R2 |
| `deskops.doc_access` | `deskops.runtime` | R4 |
| `deskops.domain_tree` | `deskops.bootstrap` | R3 |
| `deskops.graph.desk_graph` | `deskops.desk_seed` | R2 |
| `deskops.integrate` | `deskops.graph.checks` | R6 |
| `deskops.lifecycle` | `deskops.desk_seed` | R2 |
| `deskops.operations` | `deskops.services.closure` | R8/§partir |
| `deskops.queue` | `deskops.cli.commands.message` | R6 |
| `deskops.queue` | `deskops.cli.render` | R6 |
| `deskops.runtime.desk_agents` | `deskops.doc_access` | R8 |
| `deskops.runtime.desk_agents` | `deskops.models` | R8-tipos |
| `deskops.runtime.desk_agents` | `deskops.runtime.herdr` | R8 |
| `deskops.runtime.initializer` | `deskops.operations` | R6 |
| `deskops.services.atoms` | `deskops.graph.checks` | R6/D5 |
| `deskops.services.atoms` | `deskops.operations` | R10 |
| `deskops.services.tasks` | `deskops.bootstrap` | R3 |
| `deskops.services.tasks` | `deskops.operations` | R10 |
| `deskops.services.tasks` | `deskops.runtime` | R4 |
| `deskops.specs.compiler` | `deskops.cli.model_introspection` | R4 |

Total módulos en la tabla de asignación: 133. Ninguno queda sin asignar (los `mixto` son los dos a partir, con destino por rangos arriba).
