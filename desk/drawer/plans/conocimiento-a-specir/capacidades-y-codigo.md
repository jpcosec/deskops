# Capacidades y otros átomos frente al código que los implementa

Base: `inventario.md` (anexo A, grupos "capacidad" 36 y "otro" 13). Para cada átomo se buscó el código en `deskops2/` (el paquete que queda) y en `deskops/` (el paquete viejo). El estado dice si el docstring de esa función ya dice lo mismo que el átomo: **lo dice**, **a medias** (se anota qué falta), **no lo dice** (sin docstring o sin relación) o **sin código** (no hay función que lo implemente). Las rutas son relativas a `deskops/` salvo `tests/`. Los docstrings se leyeron con `ast`, sin cambiarlos.

## Parte 1a. Grupo "capacidad" (36)

| # | Átomo | Qué dice | deskops2: función y estado | deskops: función y estado |
|---|---|---|---|---|
| 1 | `atom-add-task-from-yaml-rechaza-un-item-de-lista-que-yaml-leyo-como-dict` | `add task --from-yaml` rechaza un ítem de lista que YAML leyó como dict, nombrando campo e ítem | `operations/flow.py:_read_yaml_source`; el rechazo no existe aquí (solo valida que sea un mapping): no lo dice | `surfaces/cli/parse_input.py:_ensure_string_list_items`: lo dice |
| 2 | `atom-al-llegar-una-nota-al-inbox-deskops-despierta-a-la-identidad-scion-del-desk-si-su-config-lo-pide` | `message send` despierta la identidad scion del desk; compuerta de memoria; `message wake` a mano | `operations/mensajes.py:_wake_identity`: a medias (no dice que encola `wake-identity` ni el rc 3 del wake manual) | `runtime/wake.py:wake_identity`: a medias (mismo faltante) |
| 3 | `atom-atom-folder-axis-is-one-configurable-tag-namespace` | `atom_folder_axis` fija una carpeta por átomo; anidado por punto; varios valores se rechazan; `atoms reorganize` | `operations/atomos.py:_atom_doc_path`: a medias (falta anidado por punto y el rechazo explícito; `reorganize` no existe en deskops2) | `core/atoms.py:reorganize_atoms`: a medias (falta anidado por punto y reapuntar el store) |
| 4 | `atom-atom-lifecycle-includes-validate-and-delete-with-inbound-reference-guard` | `atoms validate` y `atoms delete` (con guarda de referencias entrantes y `--force`) | `operations/atomos.py:atoms_validate` y `atoms_delete`: a medias (no dicen crossroads de dominio ni `--force`) | `core/atoms.py:validate_atoms` y `delete_atom`: no lo dice (sin docstring) |
| 5 | `atom-atom-lifecycle-is-complete-create-from-source-split-merge` | `atoms` hace split, merge y create-from-source con procedencia exacta; bloquea ante ambigüedad sin `--force` | `operations/atomos.py:atoms_create` (lo dice), `atoms_merge` (a medias: falta preservar procedencia); split: sin código. Estado: a medias | `core/atoms.py:create_atom_from_source` y `merge_atom`: no lo dice; split: sin código |
| 6 | `atom-atomdoc-e-inboxnotedoc-ganan-conversation-ref-add-atom-message-send-y-list-atoms-aceptan-conv` | `conversation_ref` en AtomDoc e InboxNoteDoc; `--conv` en add atom, message send, list atoms | `operations/atomos.py:add_atom` y `list_atoms`: a medias (falta el formato `conv:<uuid>` o `#thread`; `message_send` no lo menciona) | `core/atoms.py:list_atoms` y `_atom_listed`: no lo dice |
| 7 | `atom-build-neighbours-de-absolute-paths-resuelve-el-registro-con-resolve-registered-root` | `build_neighbours` resuelve cada repo con `resolve_registered_root`, igual que `repo register` | sin código | `ops/absolute_paths.py:build_neighbours`: a medias (no dice que usa `resolve_registered_root`; el átomo cita una ruta vieja) |
| 8 | `atom-canonical-project-identity-resolves-through-a-shared-registry-resolver` | un resolvedor único de identidad respalda `repo whoami` y la resolución entre desks; identidades duplicadas fallan | `operations/registro.py:_whoami` y `operations/_comun.py:_registry_entries`: a medias (no dice que lo comparte con el cruce de desks ni el fallo por duplicado) | `core/identity.py:what_repository_am_i_in`: a medias (explica los flags, no el fallo por duplicado) |
| 9 | `atom-codebase-surfaces-generate-atom-candidates` | superficies grandes de código se cruzan con aristas etiquetadas; cada arista es un candidato a átomo | sin código | sin código |
| 10 | `atom-cross-desk-inbox-delivery-is-verifiable-and-acknowledgeable` | entrega entre desks con resultado estructurado (`verified`), y `message ack` que registra quién y cuándo | `operations/mensajes.py:message_send`, `message_ack`: a medias (el ack borra la nota y guarda el motivo: el átomo dice otra cosa; falta `verified`) | `surfaces/cli/commands/message.py:_deliver_note`, `_ack_note`: no lo dice |
| 11 | `atom-declared-materialization-targets-are-graph-nodes` | un `target_identity` que es ruta de archivo existente se vuelve nodo `source_file` del grafo | sin código (no hay grafo en deskops2) | sin código (el extractor no está en deskops; grep sin resultados) |
| 12 | `atom-desk-health-is-measured-by-cli-diagnostics` | `doctor` separa errores (exit 1) de alertas (exit 0), `--repair` solo sobre errores | `operations/mantenimiento.py:doctor`: a medias (dice detectar y reparar; no separa errores y alertas ni los códigos de salida) | `surfaces/cli/commands/doctor.py:run`: no lo dice |
| 13 | `atom-desk-workspaces-classify-as-absent-empty-legacy-or-current` | `classify_desk` devuelve absent/empty/legacy/current | sin código | `ops/desk_inspection.py:classify_desk`: no lo dice |
| 14 | `atom-deskops-init-agrega-deskops-log-al-gitignore-del-repo` | `init` agrega `.deskops.log` al `.gitignore` sin duplicar | sin código | `ops/bootstrap.py:ensure_log_ignored`: lo dice |
| 15 | `atom-deskops-init-id-fija-la-project-identity-repo-whoami-set-la-cambia-por-cli-y-repo-register-avisa` | `init --id`, `repo whoami --set`, aviso en `repo register` | `operations/registro.py:repo_whoami`: a medias (no menciona `--set`; `init --id` y el aviso no existen) | `core/project_identity.py:set_project_identity`: a medias (solo la reescritura; falta `init --id` y el aviso) |
| 16 | `atom-deskops-init-y-desk-update-apply-instalan-el-merge-driver-de-sldb-en-el-repo-del-desk` | instala el merge driver de sldb; idempotente; fuera de git no hace nada | `desk.py:_ensure_merge_driver`: lo dice | `ops/bootstrap.py:ensure_merge_driver`: lo dice |
| 17 | `atom-deskops-queue-job-set-edita-los-trabajos-de-la-cola` | `queue job set` cambia un campo de un trabajo, valida, sale 2 sin escribir si falla | sin código | `runtime/queue.py:set_job_field`: lo dice (sin el rc 2 ni `dispatch-reap`) |
| 18 | `atom-deskops-resuelve-documentos-por-los-selectores-de-sldb` | los selectores (id, archivo, stem, fragmento) pasan por `sldb.api.select_documents`, exacto antes que prefijo | `documents.py:resolve`: a medias (dice exacto/`Tipo:id`/prefijo; usa `indexed_documents`, no `select_documents`) | `core/doc_access.py:resolve_document`: a medias (misma regla; usa `index_entries`, no `select_documents`) |
| 19 | `atom-doctor-e-init-reportan-el-layout-viejo-de-sldb-con-el-remedio-migrate-layout` | `doctor` e `init` avisan del layout viejo de `.sldb` con el remedio `migrate-layout` | sin código | `ops/migrations/sldb_layout.py:remedy`: no lo dice |
| 20 | `atom-doctor-no-alerta-como-lost-los-recibos-de-una-tarea-cerrada` | una tarea con commit `closeout: <id>` o trailers cuenta como cerrada y sus recibos no alertan `lost` | sin código | `ops/doctor_findings.py:closed_task_ids`: a medias (dice trailers; no el asunto exacto `closeout: <id>`) |
| 21 | `atom-doctor-separates-unmodeled-desk-surfaces-from-broken-tracking` | `doctor` excluye superficies legítimamente sin modelo del chequeo de documentos sin trackear | sin código | `ops/desk_inspection.py:unmodeled_desk_markdown_docs`: no lo dice |
| 22 | `atom-drawer-remove-retira-un-plan-entero-los-assets-de-un-issue-y-entradas-no-md-por-stem-y-registra-reas` | `drawer remove` retira plan entero, assets de issue, `.yml` por stem y registra `--reason`/`--ref` | `operations/cajon.py:drawer_remove`: a medias (dice archivo, issue con assets y plan; falta stem de no-md, guarda de referencias, motivo) | `core/drawer.py:remove_entry`: a medias (dice archivo, referencias y guarda `from_drawer`; falta plan entero y assets) |
| 23 | `atom-el-mcp-de-deskops-cubre-el-uso-diario-del-cli-y-deja-fuera-administracion-e-instalacion` | el MCP delega en las operaciones; qué comandos cubre es un dato (`MCP_SURFACE`); escrituras exigen nivel 1 | `surfaces/mcp.py:build_mcp`: a medias (una herramienta por función con `mcp`; no habla de uso diario vs administración ni de niveles) | `surfaces/mcp_extension.py` (docstring del módulo) y `surfaces/mcp_surface.py:MCP_SURFACE`: lo dice |
| 24 | `atom-el-runtime-profile-traduce-los-tools-del-roledoc-al-vocabulario-de-claude-y-deriva-el-alias-de-model` | traduce tools de RoleDoc a nombres de Claude y deriva `large/medium/small` | sin código (`models/runtime_profile.py` es solo el modelo) | `core/materializers/runtime_profiles.py:build_agent_spec_args` y `runtime/scion.py:model_alias_for`: a medias (no dicen la tabla de traducción ni el caso medium) |
| 25 | `atom-graph-export-y-self-reflection-escriben-su-salida-derivada-en-sldb-cache` | la salida derivada va a `.sldb_cache`, no a `.sldb` | sin código | `ops/graph/self_reflection.py:write_self_reflection_report`: a medias (dice "payload derivado en el índice del store", no `.sldb_cache`: posible desfase) |
| 26 | `atom-graph-missing-separa-los-archivos-que-una-tarea-abierta-va-a-crear-de-las-referencias-rotas` | `graph missing` clasifica `planned_target` como informativo | sin código | `ops/graph/checks.py:_classify_planned_target`: lo dice |
| 27 | `atom-la-alerta-lost-de-doctor-nombra-el-remedio-real` | la alerta `lost` dice "restore it from git or close it with closeout resolved-by" | sin código | `surfaces/cli/commands/doctor.py:run`: no lo dice |
| 28 | `atom-la-estructura-inicial-de-un-desk-se-declara-en-el-paquete-de-deskops-y-la-aplica-sldb` | carpetas y semillas se declaran en `desk_declaration.yaml` y las aplica `sldb.api.scaffold_store` | `desk.py:init_desk`: a medias (idempotente; no dice que viene de la declaración ni de sldb) | `ops/desk_seed.py:seed_desk`: lo dice |
| 29 | `atom-la-ficha-de-repo-del-registro-declara-owns-paths-y-owns-topics-y-deskops-owner-responde-el-dueno` | `owns_paths`/`owns_topics`, `deskops owner`, `message send --to unowned` | `operations/registro.py:owner`: a medias (dice que imprime el dueño; no `unowned` ni la config local) | `surfaces/cli/commands/repo.py:_load_owner_entries`, `_report_owner_matches`: no lo dice |
| 30 | `atom-repo-register-accepts-explicit-path-and-registry-errors-name-the-fix` | `repo register <name> --path` explícito; errores del registro nombran el arreglo | `operations/registro.py:repo_register`: a medias (dice registrar; no dice la ruta explícita ni los errores accionables) | `surfaces/cli/commands/repo.py:register`: no lo dice |
| 31 | `atom-runtime-template-de-scion-escribe-image-resources-volumes-kubernetes-y-telemetry-en-scion-env-yaml-y` | `runtime template` escribe `scion-env.yaml`; `scion_start_argv` agrega `--config`; roles de hijos | sin código | `runtime/scion.py:scion_start_argv`: a medias (dice `--config`; faltan el template, los roles y el `--type` sin prefijo) |
| 32 | `atom-self-generating-spec-derived-cli` | el CLI deriva add/list/show/edit de los modelos Pydantic de `ARTIFACT_SUBJECTS` | `surfaces/cli.py:build_app`: a medias (se deriva de las funciones de `operations`, no de los modelos: el mecanismo cambió) | `core/doc_access.py:ARTIFACT_SUBJECTS` y `surfaces/cli/registry.py`: no lo dice |
| 33 | `atom-sldb-extraction-reads-values-relative-to-the-template-s-own-text` | `TemplateExtractor`/`DataExtractor`: sin el texto fijo de la plantilla el campo extrae vacío | sin código (el código es de sldb) | sin código (idem) |
| 34 | `atom-spec-to-visualization-pipeline` | el ciclo de vida se dibuja en Mermaid (`next --diagram`); el diagrama de artefactos no está expuesto | sin código | `core/workflow/next_actions.py:render_workflow_mermaid`: a medias (dice el diagrama del ciclo; `deskops.specs.mermaid` ya no existe) |
| 35 | `atom-task-bundles-are-tracked-in-the-store-at-creation-time` | `add task` crea y trackea la tarea en una transacción; si falla el registro, se deshace | `operations/_comun.py:_create_doc` (crea dentro de `_store_tx`): a medias (dice "documento nuevo trackeado"; falta el deshacer y la tarea) | `core/tasks.py:create_task_bundle`: no lo dice (habla de Board, no del trackeo) |
| 36 | `atom-typing-a-protoatom-keeps-a-redirect-stub` | tipar un protoátomo crea el documento y deja el protoátomo como stub con `typed_as` | sin código (solo valida `typed_as` en `atoms_validate`) | `core/domain_tree.py:type_protoatom`: lo dice |

## Parte 1b. Grupo "otro" (13)

Casi todos describen una prueba, un fixture o una limpieza. Cuando el "código" es un archivo de prueba o de datos sin función, se pone como "sin código" y se nombra el archivo.

| # | Átomo | Qué dice | deskops2 | deskops |
|---|---|---|---|---|
| 1 | `atom-deskops-automates-repeated-workflow-obligations` | deskops existe para automatizar obligaciones repetidas del flujo | sin código (es un propósito) | sin código |
| 2 | `atom-deskops-imports-sldb-cli-helpers-from-their-current-modules` | deskops importa los helpers de sldb de su módulo actual | sin código | sin código (los imports hoy son de `sldb.api`; el átomo nombra `sldb.cli.*` y quedó viejo) |
| 3 | `atom-el-golden-de-help-de-deskops-drawer-refleja-la-descripcion-nueva-de-drawer-remove` | regeneración del golden de ayuda de `drawer` | sin código | sin código (`tests/fixtures/golden/help/deskops_drawer.txt`) |
| 4 | `atom-el-snapshot-de-contratos-de-modelo-acepta-el-cambio-solo-de-descripcion-de-ruledoc` | el snapshot de contratos acepta el cambio de `RuleDoc` | sin código | sin código (`tests/fixtures/model_contract_hashes.json`) |
| 5 | `atom-init-y-sus-tests-asumen-la-resolucion-por-nombre-de-enlaces-de-sldb-3` | `init` no repara un enlace que sldb resuelve por nombre | sin código | sin código (`tests/test_doctor_model_registration.py`) |
| 6 | `atom-la-copia-empaquetada-de-la-faq-deskops-data-faq-md-es-identica-a-docs-faq-md` | `data/faq.md` es copia byte a byte de `docs/faq.md` | sin código (archivo `deskops2/data/faq.md`) | sin código (archivo `deskops/data/faq.md`) |
| 7 | `atom-la-suite-de-deskops-en-un-solo-proceso-cabe-en-memorymax-2g-gracias-a-una-fixture-autouse-que-limpia` | fixture autouse que limpia cachés globales entre tests | sin código | `tests/conftest.py:_clear_global_caches`: lo dice |
| 8 | `atom-los-4-atomos-de-salud-del-desk-dejan-de-dar-ruido-estructural-en-sldb-stores-check` | edición de 4 átomos para quitar ruido del store | sin código | sin código |
| 9 | `atom-los-bloques-bash-runnable-del-manual-del-operador-se-ejecutan-en-orden-contra-el-cli-real` | los bloques `bash runnable` del manual se ejecutan en orden | sin código | `tests/arquitectura/test_operator_manual.py` (docstring del módulo): lo dice (sin el mínimo de 15 bloques) |
| 10 | `atom-operations-py-es-una-fachada-y-cada-artefacto-declara-su-forma-en-su-modelo` | `operations` es solo fachada; la forma de cada artefacto es atributo de su modelo | `operations/interface.py` (docstring del módulo): a medias (dice que es la declaración de las operaciones; no habla de fachada ni de `id_pattern`/`status_default`) | `operations/__init__.py` (docstring del módulo): lo dice (sin los atributos de modelo) |
| 11 | `atom-se-borra-el-detector-legacy-de-related-atoms-y-los-alias-scaffold-desk-y-ensure-lifecycle-graph` | se borran `LEGACY_FIELDS` y alias viejos | sin código (borrado; grep sin resultados) | sin código (borrado) |
| 12 | `atom-se-borro-el-camino-legacy-de-deskops-message-sin-subcomando-es-un-error-de-uso` | `deskops message` sin subcomando sale con rc 2 | sin código | `surfaces/cli/commands/message.py:run`, `_run_message_command`: no lo dice |
| 13 | `atom-un-cambio-de-contrato-de-un-modelo-se-registra-a-propósito-en-el-snapshot-y-en-el-store` | un cambio de contrato se acepta actualizando el fixture junto con la migración | sin código | sin código (`tests/fixtures/model_contract_hashes.json`, `test_model_contract_snapshot`) |

## Conteo de la parte 1

Cuenta cada átomo una vez por paquete.

| Estado | deskops2: capacidad (36) | deskops2: otro (13) | deskops2 total (49) | deskops: capacidad (36) | deskops: otro (13) | deskops total (49) |
|---|---|---|---|---|---|---|
| lo dice | 1 | 0 | **1** | 8 | 3 | **11** |
| a medias | 17 | 1 | **18** | 12 | 0 | **12** |
| no lo dice | 1 | 0 | **1** | 13 | 1 | **14** |
| sin código | 17 | 12 | **29** | 3 | 9 | **12** |

Lectura: deskops2 todavía no tiene la mayor parte de lo que describen estos átomos (29 de 49 sin código); donde sí hay función, casi siempre el docstring dice la mitad. En deskops (el viejo) el código sí existe en 37 de 49, pero 14 no tienen docstring que lo diga.

Dos señales de átomos que ya no calzan con el código (para revisar, no se tocaron): el 10 de la parte 1a (el `ack` de deskops2 borra la nota; el átomo dice que la cierra y registra quién y cuándo) y el 25 (el docstring de deskops dice que la salida va al índice del store, no a `.sldb_cache`). El 2 de "otro" nombra módulos de sldb que deskops ya no importa.

## Parte 2. Átomos dudosos entre política, definición y capacidad

Solo los de verdad dudosos (26). Los de política se juzgaron por título y respuesta en la pasada del inventario; los de capacidad, además, por su código.

| Átomo | Grupo actual | Segundo grupo posible | Razón de la duda |
|---|---|---|---|
| `atom-desk-is-document-data-only` | política | definición | dice qué es `desk/` (solo datos de documentos), pero también prohíbe meter código ahí |
| `atom-deskops-models-are-sldb-documents` | política | definición | afirma qué son los modelos de deskops, sin decir "debe" |
| `atom-docs-materialize-atoms-for-humans` | política | definición | "los docs son materializaciones de átomos" es a la vez regla y definición (hay otro de definición casi igual: `atom-docs-are-human-facing-atom-materializations`) |
| `atom-reverse-traceability-is-derived` | política | definición | describe cómo es la trazabilidad inversa (derivada) más que lo que se debe hacer |
| `atom-sldb-is-read-write-edit-surface` | política | definición | define el papel de sldb en deskops; el "debe" es implícito |
| `atom-kgdb-owns-relations-between-knowledge-surfaces` | política | definición | reparto de dueños (kgdb) que hoy es historia: sldb absorbió kgdb (ADR) |
| `atom-desk-health-delegates-store-diagnostics-to-sldb` | política | capacidad | es regla de reparto, pero describe lo que hace `doctor` con el store |
| `atom-deskops-message-es-el-unico-comando-de-mensajeria-del-desk` | política | capacidad | "único comando" es regla; el contenido es el comportamiento de `message` |
| `atom-message-is-the-cross-desk-transport-verb` | política | definición | dice qué es `message` en el sistema; solapa con `atom-cross-desk-inbox-delivery-is-verifiable-and-acknowledgeable` |
| `atom-la-forma-de-cada-artefacto-la-declara-su-modelo-y-el-registro-genera-add-edit-list-show` | política | capacidad | regla de diseño y descripción de cómo se generan los comandos (como `atom-self-generating-spec-derived-cli`) |
| `atom-toda-escritura-de-deskops-pasa-por-la-transacción-de-sldb` | política | capacidad | regla de todo el código, pero con efecto observable (rollback) |
| `atom-drift-checks-compare-atoms-materializations-implementation` | política | capacidad | dice qué compara `drift`, no cómo debe ser |
| `atom-source-file-relations-make-knowledge-actionable` | política | definición | explica para qué sirven las relaciones con archivos; no es regla clara |
| `atom-diagrams-generate-operational-models` | política | definición | dice qué es un diagrama en el sistema (genera modelos); poca norma |
| `atom-self-generating-spec-derived-cli` | capacidad | definición | describe cómo se arma el CLI; el mecanismo ya cambió en deskops2 (se deriva de las operaciones) |
| `atom-spec-to-visualization-pipeline` | capacidad | definición | media descripción de lo que hace `next --diagram` y media de una proyección que no está expuesta |
| `atom-codebase-surfaces-generate-atom-candidates` | capacidad | definición | no describe un comando; es un método conceptual y no tiene código |
| `atom-desk-health-is-measured-by-cli-diagnostics` | capacidad | definición | define qué es salud del desk (errores vs alertas) y describe `doctor` |
| `atom-deskops-resuelve-documentos-por-los-selectores-de-sldb` | capacidad | política | regla de que la resolución pasa por sldb, con ejemplos de comportamiento |
| `atom-task-bundles-are-tracked-in-the-store-at-creation-time` | capacidad | política | comportamiento de `add task` que también es invariante ("nunca una tarea sin trackear") |
| `atom-sldb-extraction-reads-values-relative-to-the-template-s-own-text` | capacidad | definición | describe código de sldb, no de deskops; no es capacidad de deskops |
| `atom-canonical-project-identity-resolves-through-a-shared-registry-resolver` | capacidad | política | el "debe haber un solo resolvedor" es regla; el fallo por duplicado es comportamiento |
| `atom-declared-materialization-targets-are-graph-nodes` | capacidad | definición | regla del extractor de grafo, que no vive en deskops |
| `atom-materializations-are-projections-not-read-surfaces` | definición | política | define qué es una materialización pero también prohíbe leerlas como fuente |
| `atom-spec2viz-mirrors-sldb-for-diagrams` | definición | decisión | spec2viz fue retirado; es un hecho histórico más que una definición |
| `atom-las-capas-de-deskops-son-nucleo-operacion-y-mantenimiento-y-uso-en-paquetes-separados` | definición | política | define las tres capas y dice cómo deben separarse |
| `atom-diagrams-project-knowledge-relations` | definición | política | define qué proyecta un diagrama; el "debe proyectar" es implícito |

Total de dudosos: **26**.
