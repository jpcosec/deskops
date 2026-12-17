# Inventario del conocimiento que se muda de deskops a specIR

Fecha: 2026-12-17. Solo lectura: no se tocó ningún documento del desk ni del store. Base: `desk/drawer/plans/conocimiento-a-specir/README.md` (decisión de JP, 2026-12-16).

## Cómo se contó

Cada número sale de un comando o de un conteo sobre los archivos que ese comando devolvió. Se exportó `SLDB_NO_RESIDENT=1` en cada uno. El conteo por campo y por referente se hizo con un script temporal en `/tmp` (no está en el repo) que lee los archivos de la lista de `sldb find`.

| Dato | Comando |
|---|---|
| Documentos por modelo | `sldb models list --store .sldb` |
| Lista y ruta de cada documento | `sldb find <Modelo> --type doc --store .sldb --format json` (AtomDoc, AtomAdrDoc, CrossroadDoc, ProtoAtomDoc, MaterializationContractDoc, RelationDoc) |
| Campos de cada modelo | `deskops/core/models/{atom,adr,crossroad,protoatom,materialization}.py` |
| Referencias | regex `atom-<id>` sobre `git ls-files` más los no ignorados (1930 archivos leídos; sin `runs/`, `.sldb/` ni `.git/`) |
| Títulos casi iguales | `difflib.SequenceMatcher` sobre los títulos (razón >= 0,6 o Jaccard de palabras >= 0,45) |

Nota: `deskops2/` existe en el checkout (código paralelo, mismo contenido de modelos); `docs/` tiene 21 archivos. `desk/tasks/` tiene hoy 7 tareas activas más el Board.

## 1. Conteo por modelo de conocimiento estable

`sldb models list --store .sldb`: AtomDoc 255, AtomAdrDoc 6, CrossroadDoc 1, ProtoAtomDoc 0, MaterializationContractDoc 398. Suma de átomos: 261 (255 + 6). Los ADR no están dentro de los 255: son un modelo aparte que extiende AtomDoc.

"Lleno de verdad" = no vacío, no lista vacía, no texto que empieza con `_`. Con esa regla, 3 `answer` de AtomDoc cuentan como no llenos (252 de 255) porque empiezan con `_`; no son texto de plantilla sino nombres de función en código (`_run_store_paths`, `_close`, `_git`), así que en la práctica los 255 están llenos. En ningún otro campo ni modelo el filtro quitó nada. En los átomos el campo `answer` es la sección `## Answer`; en el ADR el título vive en el encabezado `#`.


### AtomDoc: 255 documentos

| Campo | Lleno de verdad | Sobre |
|---|---|---|
| id | 255 | 255 |
| title | 255 | 255 |
| five_wh_one_plus | 255 | 255 |
| answer | 252 | 255 |
| tags | 239 | 255 |
| provenance | 21 | 255 |
| conversation_ref | 0 | 255 |
| pointers | 2 | 255 |

### AtomAdrDoc: 6 documentos

| Campo | Lleno de verdad | Sobre |
|---|---|---|
| id | 6 | 6 |
| title | 6 | 6 |
| atom_type | 6 | 6 |
| status | 6 | 6 |
| five_wh_one_plus | 6 | 6 |
| decided_on | 6 | 6 |
| decided_by | 6 | 6 |
| context | 6 | 6 |
| answer (Decision) | 6 | 6 |
| consequences | 6 | 6 |
| alternatives | 0 | 6 |
| supersedes | 0 | 6 |
| partial_supersedes | 1 | 6 |
| superseded_section | 1 | 6 |
| references | 6 | 6 |
| pointers | 0 | 6 |
| tags | 6 | 6 |
| provenance | 0 | 6 |
| conversation_ref | 0 | 6 |

### ProtoAtomDoc: 0 documentos

No hay documentos; no hay campos que contar.


### CrossroadDoc: 1 documentos

| Campo | Lleno de verdad | Sobre |
|---|---|---|
| id | 1 | 1 |
| path | 1 | 1 |
| title | 1 | 1 |
| content | 1 | 1 |

### MaterializationContractDoc: 398 documentos

| Campo | Lleno de verdad | Sobre |
|---|---|---|
| id | 398 | 398 |
| title | 398 | 398 |
| source_atoms | 398 | 398 |
| target_kind | 398 | 398 |
| target_identity | 398 | 398 |
| intent | 398 | 398 |
| validation | 394 | 398 |
| tags | 390 | 398 |
| provenance | 39 | 398 |

Lectura: ProtoAtomDoc está registrado y no tiene ni un documento (sin campos que migrar, solo el modelo). Los campos opcionales `provenance`, `pointers` y `conversation_ref` casi no se usan en AtomDoc; ningún átomo tiene `conversation_ref`. Los 6 ADR sí traen contexto, consecuencias y fecha. Las 398 materializaciones traen todos sus campos.


## 2. Los átomos por lo que son

Se clasificó cada átomo por su título y su respuesta (lectura de los 261, sin ayuda de herramienta: es un juicio, no una medición; los conteos de cada grupo sí son exactos). Los átomos de proceso (sección 3) se sacan antes: quedan **160** átomos de conocimiento más **101** de proceso = **261**.

| Grupo | Conteo | Qué significa |
|---|---|---|
| decisión | 13 | el átomo registra algo decidido (ADR, o "Decisión de JP ..." o una elección técnica fechada) |
| política | 53 | regla o principio que dice cómo deben ser las cosas (debería / no debe, sin ser una decisión fechada) |
| restricción | 10 | lo que NO se debe hacer (`how_not`, "no ...", compuertas de invariante) |
| capacidad | 36 | qué hace una herramienta o comando concreto de deskops (comportamiento observable) |
| definición | 21 | qué es algo (concepto, rol de un modelo) |
| estándar | 11 | formato, convención o vocabulario que otros deben seguir |
| otro | 13 | detalle de implementación, fixture de prueba o limpieza de código viejo; no es conocimiento estable de dominio |
| no sé | 3 | no calza sin leer más; no se forzó |
| **Total sin proceso** | **160** | |
| proceso (sección 3) | 101 | cómo trabaja el desk; no se muda |
| **Total de átomos** | **261** | AtomDoc 255 + AtomAdrDoc 6 |

Ejemplos (dos por grupo):

| Grupo | Id | Por qué ahí |
|---|---|---|
| decisión | `atom-sldb-absorbe-kgdb-un-sustrato-con-dos-capas-internas` | ADR aceptado de 2026-11-25 |
| decisión | `atom-deskops-exige-git-en-cada-desk` | "Decisión de JP del 25-11-2026" |
| política | `atom-atoms-are-stable-documentation-core` | principio normativo sobre qué es el núcleo de la documentación |
| política | `atom-deskops-owns-workflow-not-document-infrastructure` | reparto de responsabilidades entre deskops y sldb |
| restricción | `atom-cero-instancias-de-un-modelo-no-prueba-ausencia-de-la-capacidad` | `how_not`: no inferir ausencia por 0 documentos |
| restricción | `atom-do-not-use-instructional-text-as-model-documentation` | `how_not`: no documentar el contrato en la plantilla |
| capacidad | `atom-atom-lifecycle-is-complete-create-from-source-split-merge` | describe qué hace `deskops atoms` (split, merge) |
| capacidad | `atom-deskops-queue-job-set-edita-los-trabajos-de-la-cola` | describe un subcomando concreto |
| definición | `atom-protoatoms-are-free-atoms-captured-before-typing` | define qué es un protoátomo |
| definición | `atom-materializations-are-projections-not-read-surfaces` | define qué es una materialización |
| estándar | `atom-atom-references-carry-roles` | lista cerrada de roles de una referencia |
| estándar | `atom-los-ids-que-deskops-deriva-de-un-título-se-pliegan-a-ascii-y-los-ids-existentes-con-tilde-siguen-val` | regla de formación de ids |
| otro | `atom-el-golden-de-help-de-deskops-drawer-refleja-la-descripcion-nueva-de-drawer-remove` | nota sobre un fixture de prueba |
| otro | `atom-se-borra-el-detector-legacy-de-related-atoms-y-los-alias-scaffold-desk-y-ensure-lifecycle-graph` | registro de una limpieza de código |
| no sé | `atom-auditoria-de-atomos-y-pills-con-las-tres-preguntas` | apunta a un documento de auditoría; no se sabe si es hecho, método o índice |
| no sé | `atom-docs-configuration-md-explica-que-es-configuracion-en-deskops-y-como-se-declara-un-tipo-de-tarea` | describe un doc, no un hecho del dominio |

Dudas honestas: los límites entre política, definición y capacidad son borrosos; ~25 átomos podrían caer en el grupo vecino. 3 quedaron en "no sé". Muchos átomos de "capacidad" y "otro" describen el código actual de deskops (ver README del plan: `afdec7fbe` y `7b4e06623` reescribieron unos 28 átomos para que describieran el código); specIR probablemente no quiera mudarlos tal cual.


## 3. Átomos que en realidad son de proceso

Total: **101** de 261. Cuentan cómo trabaja el desk (rituales, cierres, revisiones, despacho, board, pills, roles). No se mudan: son pills de deskops.

Por motivo:


| Motivo | Átomos |
|---|---|
| despacho: dispatch, reap, integrate o cola de trabajos | 25 |
| ciclo de vida de tareas, board, fases, rituales o compuertas de activación | 19 |
| cierre: closeout, compuertas de cierre o commit de cierre | 16 |
| revisión: preflight, recibos, disposiciones o revisores | 12 |
| agentes y roles: qué lee, qué puede y cómo se coordina cada rol | 8 |
| inbox, cajón y promoción hacia tareas | 8 |
| hábitos de trabajo del desk (tareas, commits, pruebas por CLI real) | 7 |
| pills (contexto transitorio de subagentes): pertenecen a deskops | 6 |

| Id | Por qué es proceso |
|---|---|
| `atom-agents-read-by-decision-need` | agentes y roles: qué lee, qué puede y cómo se coordina cada rol |
| `atom-agents-read-through-semantic-tools` | agentes y roles: qué lee, qué puede y cómo se coordina cada rol |
| `atom-automatic-routines-vs-llm-tasks` | hábitos de trabajo del desk (tareas, commits, pruebas por CLI real) |
| `atom-available-tasks-are-board-routed-work` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-cada-ejecutor-de-dispatch-trabaja-en-su-propio-git-worktree-y-reap-integra-su-rama` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-cada-intento-de-dispatch-tiene-su-propio-rundoc-con-intencion-y-confirmacion-separadas` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-changes-flow-through-tasks-and-pills` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-cheap-zero-context-reviews-test-the-brief-recursively` | revisión: preflight, recibos, disposiciones o revisores |
| `atom-clean-agents-start-from-minimum-workflow-set` | agentes y roles: qué lee, qué puede y cómo se coordina cada rol |
| `atom-clean-subagent-ambiguity-review` | revisión: preflight, recibos, disposiciones o revisores |
| `atom-cli-gaps-become-tracked-work` | hábitos de trabajo del desk (tareas, commits, pruebas por CLI real) |
| `atom-cli-mutation-testing-uses-sandbox-desk-roots` | hábitos de trabajo del desk (tareas, commits, pruebas por CLI real) |
| `atom-closeout-evidence-is-declared-at-task-creation-and-verified-exactly` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-closeout-resolved-by-cierra-una-tarea-cuyo-trabajo-ya-entró-por-pr` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-closeout-validates-knowledge-surfaces` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-closeout-verify-cubre-los-archivos-bajo-un-directorio-target-sea-nodo-del-grafo-o-missing` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-closeout-verify-escribe-recibos-de-evidencia-como-reviewdoc-kind-evidence` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-closing-commits-are-tool-made-and-run-linked` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-code-changes-close-with-tests-and-commit` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-deskops-review-record-deja-recibos-reproduction-goldens-y-owner-sin-modelo` | revisión: preflight, recibos, disposiciones o revisores |
| `atom-dispatch-commitea-el-run-md-del-run-dir-junto-con-su-rundoc` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-dispatch-commitea-los-rundoc-que-escribe` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-dispatch-start-no-falla-si-el-rundoc-de-la-identidad-ya-esta-trackeado` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-dispatch-start-sincroniza-el-template-de-scion-por-su-ruta` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-dispatch-start-solo-se-frena-por-la-memoria-de-la-maquina-o-porque-la-tarea-ya-tiene-agente` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-dispatch-start-tester-espera-a-que-la-rama-del-ejecutor-este-integrada` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-do-not-atomize-a-coherent-deliverable-into-disconnected-tasks` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-drawer-is-not-active-work` | inbox, cajón y promoción hacia tareas |
| `atom-drawers-feed-tasks-through-promotion` | inbox, cajón y promoción hacia tareas |
| `atom-el-board-declara-las-fases-del-dag` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-el-commit-de-cierre-stagea-solo-lo-que-escribio-el-cierre-en-sldb` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-el-gate-atom-materialization-del-closeout-acepta-un-atomo-declarado-por-la-tarea-que-cita-el-archivo` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-el-gate-de-tests-del-closeout-acepta-archivos-de-test-de-typescript` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-el-gate-de-tests-del-closeout-acepta-pruebas-de-node` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-el-gate-de-tests-del-closeout-acepta-py-bajo-cualquier-tests-del-repo-o-declarados-en-files` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-el-reap-encola-el-tester-tras-integrar-un-ejecutor` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-en-modo-pr-la-rama-task-id-vive-en-su-propio-worktree-y-el-checkout-principal-nunca-cambia-de-rama` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-every-change-needs-descriptive-commit` | hábitos de trabajo del desk (tareas, commits, pruebas por CLI real) |
| `atom-first-safe-action-follows-read-route` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-inbox-is-coordination-intake` | inbox, cajón y promoción hacia tareas |
| `atom-inbox-routes-external-needs-toward-work` | inbox, cajón y promoción hacia tareas |
| `atom-integrate-corre-la-suite-con-basetemp-propio-y-limpia-temporales-de-corridas-muertas` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-integrate-en-modo-pr-termina-en-un-pr-hacia-la-rama-base-declarada` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-integrate-extiende-el-tip-a-head-cuando-despues-del-closeout-solo-hay-commits-de-desk` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-integrate-extiende-el-tip-sobre-un-merge-de-la-rama-remota` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-integrate-no-empuja-por-separado-un-commit-de-codigo-que-no-avanza-rapido-sobre-el-remoto` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-integrate-saltea-el-push-del-sha-de-codigo-cuando-ya-es-ancestro-de-origin` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-la-consistencia-del-ciclo-de-vida-de-una-tarea-es-un-validador-de-taskdoc` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-la-guia-versionada-de-deskops-dice-que-los-cambios-solo-de-desk-van-en-el-checkout-principal` | hábitos de trabajo del desk (tareas, commits, pruebas por CLI real) |
| `atom-la-limpieza-de-pytest-of-scion-en-dispatch-reap-se-redirige-por-entorno-y-los-tests-del-cli-no-tocan` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-large-worktree-changes-need-explanatory-slices` | hábitos de trabajo del desk (tareas, commits, pruebas por CLI real) |
| `atom-las-transiciones-del-ciclo-de-vida-de-una-tarea-son-aristas-con-efectos-declarados` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-los-agentes-despachados-corren-pytest-con-basetemp-en-tmp-del-contenedor-y-reap-limpia-dev-shm-pytes` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-los-contenedores-de-scion-traen-pytest-xdist-y-la-suite-completa-corre-con-n-4` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-los-gates-de-activación-de-cada-tipo-de-tarea-son-ruledoc-semilla` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-los-rituales-context-review-y-phase-describen-la-revision-de-contexto-con-deskops-review-y-la-regla` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-operational-primitives-model` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-phase-closeout-reconciles-pills-and-next-work` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-phase-gates-prevent-agent-skipping` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-phases-are-dependency-layers-of-tasks` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-pills-are-reusable-across-tasks` | pills (contexto transitorio de subagentes): pertenecen a deskops |
| `atom-pills-are-transient` | pills (contexto transitorio de subagentes): pertenecen a deskops |
| `atom-pills-carry-transitional-task-knowledge` | pills (contexto transitorio de subagentes): pertenecen a deskops |
| `atom-pills-end-as-atoms-docs-or-deletion` | pills (contexto transitorio de subagentes): pertenecen a deskops |
| `atom-pills-index-existing-and-bound-future-context` | pills (contexto transitorio de subagentes): pertenecen a deskops |
| `atom-pills-reference-not-copy` | pills (contexto transitorio de subagentes): pertenecen a deskops |
| `atom-primitives-encode-operational-rules` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-promotion-flattens-structured-source-sections-into-task-fields` | inbox, cajón y promoción hacia tareas |
| `atom-promotion-needs-explicit-criteria` | inbox, cajón y promoción hacia tareas |
| `atom-queue-run-all-saltea-en-esa-corrida-el-trabajo-que-quedo-en-espera-por-retry-y-sigue-con-los-siguien` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-queue-run-deja-en-pending-un-trabajo-cuyo-codigo-de-salida-esta-en-retry-exit-codes` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-reap-no-pierde-los-commits-del-ejecutor` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-reap-nombra-los-archivos-que-bloquean-el-cherry-pick-con-cualquier-idioma-de-git` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-review-attestations-state-only-what-was-actually-read` | revisión: preflight, recibos, disposiciones o revisores |
| `atom-review-status-muestra-incomplete-para-un-recibo-dispuesto-como-incomplete` | revisión: preflight, recibos, disposiciones o revisores |
| `atom-review-status-preserves-current-dispositions` | revisión: preflight, recibos, disposiciones o revisores |
| `atom-rituals-precede-routines` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-role-prompts-are-tracked-documents-agent-files-are-materializations` | agentes y roles: qué lee, qué puede y cómo se coordina cada rol |
| `atom-role-tool-boundaries-and-evidence-surface` | agentes y roles: qué lee, qué puede y cómo se coordina cada rol |
| `atom-routine-based-task-execution` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-scion-coordinator-progresses-authorized-work` | agentes y roles: qué lee, qué puede y cómo se coordina cada rol |
| `atom-sin-modelo-una-tarea-se-activa-con-un-revisor-stub-declarado-como-perfil-de-runtime-no-con-un-recibo` | revisión: preflight, recibos, disposiciones o revisores |
| `atom-subagent-runs-are-linked-to-session-logs-by-hash` | agentes y roles: qué lee, qué puede y cómo se coordina cada rol |
| `atom-task-aggregate-cierra-con-el-recibo-evidence-de-commit-sin-clausula-de-hijos` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-task-board-phases` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-task-closeout-checks-pill-knowledge-graduation` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-task-lifecycle-is-cli-runnable-end-to-end` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-tasks-enable-zero-context-subagents` | hábitos de trabajo del desk (tareas, commits, pruebas por CLI real) |
| `atom-un-dispatch-start-que-falla-antes-de-que-el-agente-arranque-no-gasta-intento` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-un-integrate-exitoso-pasa-a-done-los-integrate-fallidos-ya-presentes-en-origin` | despacho: dispatch, reap, integrate o cola de trabajos |
| `atom-un-límite-de-intentos-no-autoriza-aceptar-una-contradicción` | revisión: preflight, recibos, disposiciones o revisores |
| `atom-un-pass-focal-no-prueba-el-resto-del-artefacto` | revisión: preflight, recibos, disposiciones o revisores |
| `atom-un-perfil-de-revisor-sin-instrucciones-de-sistema-se-rechaza-antes-de-correr` | revisión: preflight, recibos, disposiciones o revisores |
| `atom-un-repo-con-tests-en-otro-lenguaje-declara-su-evidencia-de-closeout-con-un-test-py-que-corre-la-suit` | cierre: closeout, compuertas de cierre o commit de cierre |
| `atom-una-disposicion-lee-toda-la-salida-del-revisor` | revisión: preflight, recibos, disposiciones o revisores |
| `atom-una-nota-del-inbox-no-va-al-drawer-la-skill-el-ritual-drawer-triage-la-ayuda-de-promote-y-los-docs-l` | inbox, cajón y promoción hacia tareas |
| `atom-una-revision-de-contexto-se-identifica-por-su-texto-y-su-motor` | revisión: preflight, recibos, disposiciones o revisores |
| `atom-used-source-artifacts-are-deleted` | inbox, cajón y promoción hacia tareas |
| `atom-work-is-board-routed-to-preserve-intent` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |
| `atom-workflow-role-model-routing` | agentes y roles: qué lee, qué puede y cómo se coordina cada rol |
| `atom-workflow-surfaces-have-operational-lifetimes` | ciclo de vida de tareas, board, fases, rituales o compuertas de activación |

Casos límite que se dejaron como conocimiento: `atom-clean-code-reduces-knowledge-drift` (política), `atom-non-durable-notes-do-not-become-atoms` y `atom-raw-signals-need-distillation-before-formalization` (metodología de átomos, no de tareas), `atom-workflow-vocabulary-separates-knowledge-and-work` (definición). Dos que podrían ir al otro lado: `atom-closeout-evidence-is-declared-at-task-creation-and-verified-exactly` (decisión del dueño de 2026-10-29, aquí como proceso) y `atom-deskops-es-un-plugin-sobre-sldb-no-una-reimplementacion` (decisión, aquí en decisión).


## 4. Qué referencia a los átomos

Método: cada mención del id completo (`atom-...`) en un archivo, sin contar el propio archivo del átomo. Archivos leídos: 1930. Las materializaciones declaran `source_atoms` en su campo: 87 átomos distintos con 405 apuntadores en total, ninguno colgante (apuntando a un id que no existe: 0).

| Tipo de referente | Átomos distintos referenciados | Menciones | Archivos distintos |
|---|---|---|---|
| tareas activas (desk/tasks) | 0 | 0 | 0 |
| materializaciones (desk/materializations) | 93 | 742 | 399 |
| documentos de relación (lifecycle, supersessions) | 2 | 4 | 1 |
| otros átomos | 3 | 3 | 2 |
| pills (desk/contexts) | 7 | 8 | 2 |
| cajón (desk/drawer) | 8 | 8 | 3 |
| inbox | 0 | 0 | 0 |
| otras superficies del desk (rituals, roles, spec, reviews, faq, steps...) | 18 | 24 | 10 |
| código deskops/ | 24 | 31 | 1 |
| código deskops2/ | 24 | 31 | 1 |
| tests/ | 6 | 23 | 8 |
| docs/ | 251 | 523 | 33 |
| raíz del repo (README, AGENTS, etc.) | 30 | 33 | 5 |

Lectura: las **tareas activas no citan ningún átomo** (las 7 de `desk/tasks/` no traen ids de átomo). Las materializaciones son el consumidor fuerte del conocimiento. En el código, la única mención de ids está en `deskops/data/faq.md` (copia empaquetada de `docs/faq.md`) y su gemelo en `deskops2/`: 24 átomos, solo en texto. Ningún `.py` cita un id completo (los `.py` mencionan el prefijo `atom-` sin id). En `docs/`, 251 átomos aparecen mencionados (los docs listan sus átomos fuente).

Átomos sin ninguna mención fuera de su archivo: 3 (`atom-decisiones-de-jp-del-2026-12-11-sobre-el-orden-de-e1-e3-el-board-e2-y-traderbot`, `atom-un-perfil-de-revisor-sin-instrucciones-de-sistema-se-rechaza-antes-de-correr`, `atom-una-revision-de-contexto-se-identifica-por-su-texto-y-su-motor`).

### Los 10 átomos más referenciados

Total = todas las menciones. `src_atoms` = cuántas materializaciones lo declaran en `source_atoms` (subconjunto de la columna "mater.").

| # | Átomo | Total | tareas | mater. | relación | átomos | pills | cajón | desk otros | deskops/ | deskops2/ | tests | docs | src_atoms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `atom-un-solo-vocabulario-de-tags-semanticos-en-deskops-resuelto-por-el-store-semantico-de-sldb` | 85 | 0 | 84 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 42 |
| 2 | `atom-la-ficha-de-repo-del-registro-declara-owns-paths-y-owns-topics-y-deskops-owner-responde-el-dueno` | 38 | 0 | 34 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 2 | 17 |
| 3 | `atom-deskops-message-es-el-unico-comando-de-mensajeria-del-desk` | 37 | 0 | 32 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 3 | 16 |
| 4 | `atom-docs-are-human-facing-atom-materializations` | 36 | 0 | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 1 | 1 | 28 | 0 |
| 5 | `atom-atomdoc-e-inboxnotedoc-ganan-conversation-ref-add-atom-message-send-y-list-atoms-aceptan-conv` | 29 | 0 | 28 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 14 |
| 6 | `atom-deskops-queue-job-set-edita-los-trabajos-de-la-cola` | 24 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 11 |
| 7 | `atom-closeout-evidence-is-declared-at-task-creation-and-verified-exactly` | 22 | 0 | 8 | 0 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 9 | 8 |
| 8 | `atom-la-estructura-inicial-de-un-desk-se-declara-en-el-paquete-de-deskops-y-la-aplica-sldb` | 21 | 0 | 12 | 0 | 0 | 0 | 0 | 0 | 2 | 2 | 0 | 5 | 6 |
| 9 | `atom-deskops-es-un-plugin-sobre-sldb-no-una-reimplementacion` | 20 | 0 | 9 | 0 | 0 | 0 | 1 | 0 | 2 | 2 | 0 | 6 | 9 |
| 10 | `atom-documents-point-to-atoms` | 20 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 17 | 3 | 0 |

## 5. Duplicados o reemplazados

Comandos y métodos: campo `status` de AtomAdrDoc (`sldb find AtomAdrDoc ...` y lectura del front matter), campos `supersedes` y `partial_supersedes`, el documento de relación `desk/supersessions/`, y comparación de títulos con difflib.

### Reemplazo declarado

| Qué | Resultado |
|---|---|
| Átomos con `status: superseded` | 0 (los 6 ADR están `accepted`; los 255 AtomDoc no tienen campo `status`) |
| Átomos con `supersedes` lleno (reemplazo total) | 0 |
| Átomos con `partial_supersedes` lleno | 1 |
| Documentos en `desk/supersessions/` | 1 relación (más el tipo `type-supersedes.md`) |

El único reemplazo: `atom-pron-queda-archivado-y-la-puerta-al-store-es-la-api-de-sldb` reemplaza solo la sección "pron is a semantic shell" de `atom-sldb-absorbe-kgdb-un-sustrato-con-dos-capas-internas`, que sigue `accepted`. Está registrado también como RelationDoc `desk/supersessions/supersedes-atom-pron-queda-archivado-...md`.

Texto que sugiere reemplazo: 11 átomos mencionan "supersed", "reemplaz", "obsolet", "sustituy" o "ya no" en su respuesta. No se leyeron uno por uno; son candidatos a revisar, no reemplazos declarados:

- `atom-decisiones-de-jp-del-2026-12-11-sobre-el-orden-de-e1-e3-el-board-e2-y-traderbot`
- `atom-deskops-message-es-el-unico-comando-de-mensajeria-del-desk`
- `atom-dispatch-commitea-los-rundoc-que-escribe`
- `atom-en-deskops-el-store-de-sldb-se-versiona-entero-y-solo-la-caché-se-ignora`
- `atom-init-y-sus-tests-asumen-la-resolucion-por-nombre-de-enlaces-de-sldb-3`
- `atom-integrate-corre-la-suite-con-basetemp-propio-y-limpia-temporales-de-corridas-muertas`
- `atom-la-alerta-lost-de-doctor-nombra-el-remedio-real`
- `atom-la-estructura-inicial-de-un-desk-se-declara-en-el-paquete-de-deskops-y-la-aplica-sldb`
- `atom-las-transiciones-del-ciclo-de-vida-de-una-tarea-son-aristas-con-efectos-declarados`
- `atom-reap-no-pierde-los-commits-del-ejecutor`
- `atom-stale-state-causes-agent-hallucination`

### Pares con título casi igual (todos "posible", ninguno confirmado leyendo ambos cuerpos)

| Posible | Id A | Id B | Razón de título | Palabras comunes |
|---|---|---|---|---|
| posible | `atom-docs-are-human-facing-atom-materializations` | `atom-main-docs-are-composed-materializations` | 0.72 | 0.43 |
| posible | `atom-el-gate-de-tests-del-closeout-acepta-archivos-de-test-de-typescript` | `atom-el-gate-de-tests-del-closeout-acepta-pruebas-de-node` | 0.76 | 0.58 |
| posible | `atom-el-gate-de-tests-del-closeout-acepta-pruebas-de-node` | `atom-el-gate-de-tests-del-closeout-acepta-py-bajo-cualquier-tests-del-repo-o-declarados-en-files` | 0.67 | 0.41 |
| posible | `atom-el-gate-de-tests-del-closeout-acepta-archivos-de-test-de-typescript` | `atom-el-gate-de-tests-del-closeout-acepta-py-bajo-cualquier-tests-del-repo-o-declarados-en-files` | 0.65 | 0.39 |
| posible | `atom-deskops` | `atom-deskops-architecture` | 0.52 | 0.50 |
| posible | `atom-deskops-es-un-paquete-sobre-sldb-api-y-no-importa-internos-de-sldb` | `atom-deskops-es-un-plugin-sobre-sldb-no-una-reimplementacion` | 0.63 | 0.40 |
| posible | `atom-desk-health-delegates-store-diagnostics-to-sldb` | `atom-desk-health-is-measured-by-cli-diagnostics` | 0.65 | 0.27 |
| posible | `atom-la-consistencia-del-ciclo-de-vida-de-una-tarea-es-un-validador-de-taskdoc` | `atom-las-transiciones-del-ciclo-de-vida-de-una-tarea-son-aristas-con-efectos-declarados` | 0.63 | 0.32 |
| posible | `atom-materialization-contracts-bind-source-output-validation` | `atom-materializations-declare-source-atoms` | 0.63 | 0.11 |
| posible | `atom-deskops-reads-and-writes-through-sldb` | `atom-deskops-should-read-through-sldb-compositions` | 0.61 | 0.33 |

Notas: el trío de compuertas de tests del closeout (TypeScript, node, `.py` bajo `tests/`) parece una sola regla dicha tres veces. `atom-deskops` y `atom-deskops-architecture` son los dos más cortos (respuestas de una línea) y podrían ser el mismo. Los dos de "docs" y los dos de "plugin/paquete sobre sldb" dicen casi lo mismo desde dos fechas.


## Anexo A. Ids por grupo (sección 2)


### decisión (13)

- `atom-contenedores-scion-venv-propio-con-uv-python-3-12-via-a`
- `atom-decisiones-de-jp-del-2026-12-11-sobre-el-orden-de-e1-e3-el-board-e2-y-traderbot`
- `atom-deskops-es-un-plugin-sobre-sldb-no-una-reimplementacion`
- `atom-deskops-exige-git-en-cada-desk`
- `atom-el-mecanismo-de-notaciones-queda-en-sldb-y-su-contenido-pasa-a-specir`
- `atom-el-store-de-deskops-no-federa-el-store-de-spec2viz`
- `atom-en-deskops-el-store-de-sldb-se-versiona-entero-y-solo-la-caché-se-ignora`
- `atom-la-superficie-es-un-contrato-de-editores-texto-y-grafo-son-sus-dos-casos`
- `atom-networkx-is-first-graph-runtime`
- `atom-pron-queda-archivado-y-la-puerta-al-store-es-la-api-de-sldb`
- `atom-sldb-absorbe-kgdb-un-sustrato-con-dos-capas-internas`
- `atom-specir-cumple-capacidades-no-reproduce-el-codigo-de-spec2viz`
- `atom-una-taxonomia-de-comandos-servida-por-fastmcp`

### política (53)

- `atom-atoms-are-stable-documentation-core`
- `atom-big-documents-need-explicit-modeling-strategy`
- `atom-cada-seccion-de-los-docs-de-deskops-cita-el-atomo-del-que-se-materializa`
- `atom-clean-code-reduces-knowledge-drift`
- `atom-cli-is-thin-over-primitives-and-sldb`
- `atom-cli-should-match-spoken-workflow-language`
- `atom-desk-health-delegates-store-diagnostics-to-sldb`
- `atom-desk-is-document-data-only`
- `atom-desk-repair-is-owned-by-deskops`
- `atom-deskops-es-un-paquete-sobre-sldb-api-y-no-importa-internos-de-sldb`
- `atom-deskops-message-es-el-unico-comando-de-mensajeria-del-desk`
- `atom-deskops-models-are-sldb-documents`
- `atom-deskops-owns-workflow-not-document-infrastructure`
- `atom-deskops-reads-and-writes-through-sldb`
- `atom-deskops-should-read-through-sldb-compositions`
- `atom-diagrams-generate-operational-models`
- `atom-divide-and-conquer-persisted-operations`
- `atom-docs-materialize-atoms-for-humans`
- `atom-documents-point-to-atoms`
- `atom-drift-checks-are-review-surfaces-not-mutators`
- `atom-drift-checks-compare-atoms-materializations-implementation`
- `atom-ease-of-use-requires-progressive-disclosure`
- `atom-el-vocabulario-de-esquema-de-los-artefactos-de-deskops-vive-en-los-modelos-no-en-spec-artifacts-ni-s`
- `atom-extensibility-is-a-contract`
- `atom-failed-sldb-paths-become-sldb-inbox-issues`
- `atom-git-history-is-the-past`
- `atom-git-ignored-skill-trees-need-tracked-drift-guards`
- `atom-git-is-explanatory-surface-for-changes`
- `atom-implementation-feedback-refines-atoms`
- `atom-instructional-text-makes-a-template-self-sufficient`
- `atom-kgdb-owns-relations-between-knowledge-surfaces`
- `atom-knowledge-graph-connects-desk-and-source-files`
- `atom-la-forma-de-cada-artefacto-la-declara-su-modelo-y-el-registro-genera-add-edit-list-show`
- `atom-materializations-declare-source-atoms`
- `atom-message-is-the-cross-desk-transport-verb`
- `atom-multi-surface-drift-is-a-core-workflow-failure-mode`
- `atom-non-durable-notes-do-not-become-atoms`
- `atom-raw-signals-need-distillation-before-formalization`
- `atom-real-cli-surfaces-prove-workflow-behavior`
- `atom-repo-artifacts-need-atom-traceability`
- `atom-reports-capture-evidence-and-next-decision-surface`
- `atom-reverse-traceability-is-derived`
- `atom-sin-dueno-lo-que-no-tiene-dueno-en-sldb-1-va-al-inbox-de-deskops`
- `atom-sldb-is-read-write-edit-surface`
- `atom-sldb-semantics-are-graph-inputs`
- `atom-source-file-relations-make-knowledge-actionable`
- `atom-stale-state-causes-agent-hallucination`
- `atom-the-deskops-ui-reads-the-desk-only-through-deskops-view-and-writes-only-through-deskops-operations`
- `atom-toda-escritura-de-deskops-pasa-por-la-transacción-de-sldb`
- `atom-un-solo-vocabulario-de-tags-semanticos-en-deskops-resuelto-por-el-store-semantico-de-sldb`
- `atom-una-invariante-de-un-solo-documento-vive-como-validador-de-su-modelo`
- `atom-unwritten-knowledge-belongs-in-atoms-or-materializations`
- `atom-upstream-routing-needs-convenient-command`

### restricción (10)

- `atom-cero-instancias-de-un-modelo-no-prueba-ausencia-de-la-capacidad`
- `atom-create-operations-should-rollback-on-failure`
- `atom-do-not-use-instructional-text-as-model-documentation`
- `atom-domain-crossroads-are-mandatory-parents`
- `atom-materialization-metadata-is-not-atom-content`
- `atom-ningun-documento-nombra-un-comando-flag-o-ruta-que-no-exista-en-el-codigo`
- `atom-orphan-artifacts-are-knowledge-system-failures`
- `atom-raw-file-reads-flatten-knowledge-layers`
- `atom-rendered-diagrams-are-projections`
- `atom-separar-procedencia-exige-comparar-todas-las-columnas-contra-la-versión-previa`

### capacidad (36)

- `atom-add-task-from-yaml-rechaza-un-item-de-lista-que-yaml-leyo-como-dict`
- `atom-al-llegar-una-nota-al-inbox-deskops-despierta-a-la-identidad-scion-del-desk-si-su-config-lo-pide`
- `atom-atom-folder-axis-is-one-configurable-tag-namespace`
- `atom-atom-lifecycle-includes-validate-and-delete-with-inbound-reference-guard`
- `atom-atom-lifecycle-is-complete-create-from-source-split-merge`
- `atom-atomdoc-e-inboxnotedoc-ganan-conversation-ref-add-atom-message-send-y-list-atoms-aceptan-conv`
- `atom-build-neighbours-de-absolute-paths-resuelve-el-registro-con-resolve-registered-root`
- `atom-canonical-project-identity-resolves-through-a-shared-registry-resolver`
- `atom-codebase-surfaces-generate-atom-candidates`
- `atom-cross-desk-inbox-delivery-is-verifiable-and-acknowledgeable`
- `atom-declared-materialization-targets-are-graph-nodes`
- `atom-desk-health-is-measured-by-cli-diagnostics`
- `atom-desk-workspaces-classify-as-absent-empty-legacy-or-current`
- `atom-deskops-init-agrega-deskops-log-al-gitignore-del-repo`
- `atom-deskops-init-id-fija-la-project-identity-repo-whoami-set-la-cambia-por-cli-y-repo-register-avisa`
- `atom-deskops-init-y-desk-update-apply-instalan-el-merge-driver-de-sldb-en-el-repo-del-desk`
- `atom-deskops-queue-job-set-edita-los-trabajos-de-la-cola`
- `atom-deskops-resuelve-documentos-por-los-selectores-de-sldb`
- `atom-doctor-e-init-reportan-el-layout-viejo-de-sldb-con-el-remedio-migrate-layout`
- `atom-doctor-no-alerta-como-lost-los-recibos-de-una-tarea-cerrada`
- `atom-doctor-separates-unmodeled-desk-surfaces-from-broken-tracking`
- `atom-drawer-remove-retira-un-plan-entero-los-assets-de-un-issue-y-entradas-no-md-por-stem-y-registra-reas`
- `atom-el-mcp-de-deskops-cubre-el-uso-diario-del-cli-y-deja-fuera-administracion-e-instalacion`
- `atom-el-runtime-profile-traduce-los-tools-del-roledoc-al-vocabulario-de-claude-y-deriva-el-alias-de-model`
- `atom-graph-export-y-self-reflection-escriben-su-salida-derivada-en-sldb-cache`
- `atom-graph-missing-separa-los-archivos-que-una-tarea-abierta-va-a-crear-de-las-referencias-rotas`
- `atom-la-alerta-lost-de-doctor-nombra-el-remedio-real`
- `atom-la-estructura-inicial-de-un-desk-se-declara-en-el-paquete-de-deskops-y-la-aplica-sldb`
- `atom-la-ficha-de-repo-del-registro-declara-owns-paths-y-owns-topics-y-deskops-owner-responde-el-dueno`
- `atom-repo-register-accepts-explicit-path-and-registry-errors-name-the-fix`
- `atom-runtime-template-de-scion-escribe-image-resources-volumes-kubernetes-y-telemetry-en-scion-env-yaml-y`
- `atom-self-generating-spec-derived-cli`
- `atom-sldb-extraction-reads-values-relative-to-the-template-s-own-text`
- `atom-spec-to-visualization-pipeline`
- `atom-task-bundles-are-tracked-in-the-store-at-creation-time`
- `atom-typing-a-protoatom-keeps-a-redirect-stub`

### definición (21)

- `atom-001`
- `atom-atom-candidates-come-from-durable-answers`
- `atom-atoms-answer-one-question`
- `atom-atoms-distill-project-knowledge`
- `atom-desk-health-is-workspace-integrity-state`
- `atom-deskops`
- `atom-deskops-architecture`
- `atom-diagrams-project-knowledge-relations`
- `atom-docs-are-human-facing-atom-materializations`
- `atom-field-oriented-document-composition`
- `atom-las-capas-de-deskops-son-nucleo-operacion-y-mantenimiento-y-uso-en-paquetes-separados`
- `atom-main-docs-are-composed-materializations`
- `atom-materialization-contracts-bind-source-output-validation`
- `atom-materializations-are-projections-not-read-surfaces`
- `atom-protoatoms-are-free-atoms-captured-before-typing`
- `atom-self-reflection-is-a-feedback-loop`
- `atom-spec-driven-artifact-architecture`
- `atom-spec-fields-compile-into-model-fields`
- `atom-spec2viz-mirrors-sldb-for-diagrams`
- `atom-specs-formalize-atoms-as-contracts`
- `atom-workflow-vocabulary-separates-knowledge-and-work`

### estándar (11)

- `atom-atom-references-carry-roles`
- `atom-atomos-pills-y-tareas-guardan-el-donde-como-punteros`
- `atom-board-context-uses-portable-document-names`
- `atom-desk-test-root-precedence-is-explicit`
- `atom-deskops-declara-el-namespace-de-tags-host`
- `atom-los-ids-que-deskops-deriva-de-un-título-se-pliegan-a-ascii-y-los-ids-existentes-con-tilde-siguen-val`
- `atom-reports-carry-minimal-reproduction-evidence`
- `atom-sldb-template-markers-declare-where-each-field-lives`
- `atom-templates-are-defined-as-model-strings`
- `atom-todo-sustantivo-de-primer-nivel-del-cli-de-deskops-está-clasificado-una-sola-vez-en-su-gramática`
- `atom-un-archivo-de-codigo-cita-los-atomos-que-implementa-y-deskops-atoms-citations-lo-comprueba`

### otro (13)

- `atom-deskops-automates-repeated-workflow-obligations`
- `atom-deskops-imports-sldb-cli-helpers-from-their-current-modules`
- `atom-el-golden-de-help-de-deskops-drawer-refleja-la-descripcion-nueva-de-drawer-remove`
- `atom-el-snapshot-de-contratos-de-modelo-acepta-el-cambio-solo-de-descripcion-de-ruledoc`
- `atom-init-y-sus-tests-asumen-la-resolucion-por-nombre-de-enlaces-de-sldb-3`
- `atom-la-copia-empaquetada-de-la-faq-deskops-data-faq-md-es-identica-a-docs-faq-md`
- `atom-la-suite-de-deskops-en-un-solo-proceso-cabe-en-memorymax-2g-gracias-a-una-fixture-autouse-que-limpia`
- `atom-los-4-atomos-de-salud-del-desk-dejan-de-dar-ruido-estructural-en-sldb-stores-check`
- `atom-los-bloques-bash-runnable-del-manual-del-operador-se-ejecutan-en-orden-contra-el-cli-real`
- `atom-operations-py-es-una-fachada-y-cada-artefacto-declara-su-forma-en-su-modelo`
- `atom-se-borra-el-detector-legacy-de-related-atoms-y-los-alias-scaffold-desk-y-ensure-lifecycle-graph`
- `atom-se-borro-el-camino-legacy-de-deskops-message-sin-subcomando-es-un-error-de-uso`
- `atom-un-cambio-de-contrato-de-un-modelo-se-registra-a-propósito-en-el-snapshot-y-en-el-store`

### no sé (3)

- `atom-auditoria-de-atomos-y-pills-con-las-tres-preguntas`
- `atom-deskops-still-reads-workflow-surfaces-as-files-where-it-could-compose-them`
- `atom-docs-configuration-md-explica-que-es-configuracion-en-deskops-y-como-se-declara-un-tipo-de-tarea`

Los 13 de decisión incluyen los 6 AtomAdrDoc (`atom-el-mecanismo-de-notaciones-queda-en-sldb-y-su-contenido-pasa-a-specir`, `atom-la-superficie-es-un-contrato-de-editores-texto-y-grafo-son-sus-dos-casos`, `atom-pron-queda-archivado-y-la-puerta-al-store-es-la-api-de-sldb`, `atom-sldb-absorbe-kgdb-un-sustrato-con-dos-capas-internas`, `atom-specir-cumple-capacidades-no-reproduce-el-codigo-de-spec2viz`, `atom-una-taxonomia-de-comandos-servida-por-fastmcp`).

## Anexo B. Crossroad

- `crossroad-knowledge-management` (único CrossroadDoc; path `knowledge-management`).

